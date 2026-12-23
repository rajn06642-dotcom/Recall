"""Model registry, candidate comparison, gated promotion, and safe rollback."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.sync_artifacts import sync_deployment_artifacts  # noqa: E402

REGISTRY_FILENAME = "registry.json"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> float:
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (y_prob >= lo) & (y_prob < hi if hi < 1.0 else y_prob <= hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(y_prob[mask])) - float(np.mean(y_true[mask])))
    return round(float(ece), 4)


def _registry_path(artifacts_dir: Path) -> Path:
    return artifacts_dir / REGISTRY_FILENAME


def save_registry(artifacts_dir: Path, registry: dict[str, Any]) -> None:
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    _registry_path(artifacts_dir).write_text(json.dumps(registry, indent=2), encoding="utf-8")


def bootstrap_registry_if_missing(artifacts_dir: Path) -> dict[str, Any]:
    """Initialize registry.json from existing active model.joblib + metrics.json if needed."""
    reg_path = _registry_path(artifacts_dir)
    if reg_path.exists():
        return json.loads(reg_path.read_text(encoding="utf-8"))

    return record_trained_model(artifacts_dir)


def record_trained_model(artifacts_dir: Path) -> dict[str, Any]:
    """Snapshot a completed direct training run, retaining older versions for rollback."""
    reg_path = _registry_path(artifacts_dir)
    registry = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else {}
    model_path = artifacts_dir / "model.joblib"
    metrics_path = artifacts_dir / "metrics.json"
    models: list[dict[str, Any]] = registry.get("models", [])
    if registry and not model_path.exists():
        raise FileNotFoundError(model_path)
    active_version: str | None = None

    if model_path.exists():
        bundle = joblib.load(model_path)
        active_version = str(bundle.get("version", "v1")) if isinstance(bundle, dict) else "v1"
        metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {}
        digest = sha256_file(model_path)
        for previous in models:
            if previous["version"] == active_version:
                if previous["sha256"] == digest and previous["status"] == "active":
                    return registry
                raise ValueError(f"Duplicate model version: {active_version}")
            if previous["status"] == "active":
                previous["status"] = "archived"
        ver_dir = artifacts_dir / "versions" / active_version
        ver_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(model_path, ver_dir / "model.joblib")
        if metrics_path.exists():
            shutil.copy2(metrics_path, ver_dir / "metrics.json")

        models.append(
            {
                "version": active_version,
                "status": "active",
                "data_source": str(metrics.get("data_source", "synthetic")),
                "created_at": str(metrics.get("trained_at", datetime.now(timezone.utc).isoformat())),
                "sha256": digest,
                "artifact_rel_path": f"versions/{active_version}/model.joblib",
                "metrics_rel_path": f"versions/{active_version}/metrics.json" if metrics_path.exists() else None,
                "brier_score": metrics.get("brier_score"),
                "roc_auc": metrics.get("roc_auc"),
                "ece": metrics.get("ece"),
            }
        )

    registry = {
        "schema_version": 1,
        "active_version": active_version,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "models": models,
    }
    save_registry(artifacts_dir, registry)
    return registry


def load_registry(artifacts_dir: Path) -> dict[str, Any]:
    return bootstrap_registry_if_missing(artifacts_dir)


def register_candidate(
    artifacts_dir: Path,
    candidate_dir: Path,
    *,
    version: str,
    data_source: str,
    metrics: dict[str, Any],
) -> dict[str, Any]:
    registry = bootstrap_registry_if_missing(artifacts_dir)
    cand_model = candidate_dir / "model.joblib"
    cand_metrics = candidate_dir / "metrics.json"
    if not cand_model.exists():
        raise FileNotFoundError(f"Candidate model missing: {cand_model}")

    rel_model = cand_model.relative_to(artifacts_dir).as_posix()
    rel_metrics = cand_metrics.relative_to(artifacts_dir).as_posix() if cand_metrics.exists() else None

    entry = {
        "version": version,
        "status": "candidate",
        "data_source": data_source,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sha256": sha256_file(cand_model),
        "artifact_rel_path": rel_model,
        "metrics_rel_path": rel_metrics,
        "brier_score": metrics.get("brier_score"),
        "roc_auc": metrics.get("roc_auc"),
        "ece": metrics.get("ece"),
    }
    registry["models"] = [m for m in registry["models"] if m["version"] != version]
    registry["models"].append(entry)
    registry["updated_at"] = datetime.now(timezone.utc).isoformat()
    save_registry(artifacts_dir, registry)
    return entry


def _eval_bundle(model_path: Path, eval_df: pd.DataFrame) -> dict[str, Any]:
    bundle = joblib.load(model_path)
    if isinstance(bundle, dict) and "model" in bundle:
        model = bundle["model"]
        feats = list(bundle.get("features") or [])
        version = str(bundle.get("version", "unknown"))
    else:
        model = bundle
        feats = []
        version = "unknown"

    if not feats:
        raise ValueError(f"Model bundle at {model_path} has no feature schema.")
    missing_cols = [c for c in feats if c not in eval_df.columns]
    if missing_cols:
        raise ValueError(f"Evaluation dataframe missing columns for {version}: {missing_cols}")

    X = eval_df[feats]
    y = eval_df["recalled_correctly"].to_numpy(dtype=int)
    probs = np.asarray(model.predict_proba(X)[:, 1], dtype=float)
    if np.any(np.isnan(probs)) or np.any(np.isinf(probs)):
        raise ValueError(f"Model {version} produced NaN or Inf probabilities.")

    return {
        "version": version,
        "n_samples": int(len(y)),
        "brier_score": round(float(brier_score_loss(y, probs)), 4),
        "log_loss": round(float(log_loss(y, np.clip(probs, 1e-6, 1 - 1e-6))), 4),
        "roc_auc": round(float(roc_auc_score(y, probs)), 4) if len(np.unique(y)) > 1 else None,
        "ece": _compute_ece(y, probs),
    }


def compare_candidate_against_active(
    artifacts_dir: Path,
    candidate_version: str,
    eval_df: pd.DataFrame,
    *,
    brier_tolerance: float = 0.002,
    ece_tolerance: float = 0.01,
    auc_tolerance: float = 0.005,
) -> dict[str, Any]:
    registry = bootstrap_registry_if_missing(artifacts_dir)
    cand_entry = next((m for m in registry["models"] if m["version"] == candidate_version), None)
    if not cand_entry:
        raise KeyError(f"Candidate version '{candidate_version}' not found in registry.")
    cand_path = artifacts_dir / cand_entry["artifact_rel_path"]
    cand_eval = _eval_bundle(cand_path, eval_df)

    active_path = artifacts_dir / "model.joblib"
    if not active_path.exists() or not registry.get("active_version"):
        return {
            "passed": True,
            "reasons": ["No active baseline model present; candidate passes initial gate."],
            "active": None,
            "candidate": cand_eval,
        }

    active_eval = _eval_bundle(active_path, eval_df)
    reasons: list[str] = []
    passed = True

    if cand_eval["brier_score"] > active_eval["brier_score"] + brier_tolerance:
        passed = False
        reasons.append(
            f"Brier score degraded: candidate={cand_eval['brier_score']} > active={active_eval['brier_score']} + {brier_tolerance}"
        )
    if cand_eval["ece"] > active_eval["ece"] + ece_tolerance:
        passed = False
        reasons.append(
            f"Calibration ECE degraded: candidate={cand_eval['ece']} > active={active_eval['ece']} + {ece_tolerance}"
        )
    if (
        cand_eval["roc_auc"] is not None
        and active_eval["roc_auc"] is not None
        and cand_eval["roc_auc"] < active_eval["roc_auc"] - auc_tolerance
    ):
        passed = False
        reasons.append(
            f"ROC-AUC degraded: candidate={cand_eval['roc_auc']} < active={active_eval['roc_auc']} - {auc_tolerance}"
        )

    if passed:
        reasons.append("Candidate satisfies all Brier, ECE, and ROC-AUC promotion gates.")

    return {
        "passed": passed,
        "reasons": reasons,
        "active": active_eval,
        "candidate": cand_eval,
    }


def promote_candidate(
    artifacts_dir: Path,
    candidate_version: str,
    *,
    eval_df: pd.DataFrame | None = None,
    force: bool = False,
    sync_backend: bool = False,
) -> dict[str, Any]:
    registry = bootstrap_registry_if_missing(artifacts_dir)
    cand_entry = next((m for m in registry["models"] if m["version"] == candidate_version), None)
    if not cand_entry:
        raise KeyError(f"Candidate version '{candidate_version}' not found in registry.")

    comparison: dict[str, Any] | None = None
    if not force:
        if eval_df is None:
            raise ValueError("Validation dataframe (eval_df) is required to promote a candidate unless force=True.")
        comparison = compare_candidate_against_active(artifacts_dir, candidate_version, eval_df)
        if not comparison["passed"]:
            raise RuntimeError(f"Promotion blocked by validation gate: {'; '.join(comparison['reasons'])}")

    prev_active = registry.get("active_version")
    active_model_path = artifacts_dir / "model.joblib"
    active_metrics_path = artifacts_dir / "metrics.json"
    if prev_active and active_model_path.exists():
        prev_dir = artifacts_dir / "versions" / str(prev_active)
        prev_dir.mkdir(parents=True, exist_ok=True)
        if not (prev_dir / "model.joblib").exists():
            shutil.copy2(active_model_path, prev_dir / "model.joblib")
        if active_metrics_path.exists() and not (prev_dir / "metrics.json").exists():
            shutil.copy2(active_metrics_path, prev_dir / "metrics.json")

    cand_model = artifacts_dir / cand_entry["artifact_rel_path"]
    ver_dir = artifacts_dir / "versions" / candidate_version
    ver_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(cand_model, ver_dir / "model.joblib")
    shutil.copy2(cand_model, active_model_path)

    if cand_entry.get("metrics_rel_path"):
        cand_metrics = artifacts_dir / str(cand_entry["metrics_rel_path"])
        if cand_metrics.exists():
            shutil.copy2(cand_metrics, ver_dir / "metrics.json")
            shutil.copy2(cand_metrics, active_metrics_path)

    for m in registry["models"]:
        if m["version"] == prev_active and m["status"] == "active":
            m["status"] = "archived"
        elif m["version"] == candidate_version:
            m["status"] = "active"
            m["artifact_rel_path"] = f"versions/{candidate_version}/model.joblib"
            if (ver_dir / "metrics.json").exists():
                m["metrics_rel_path"] = f"versions/{candidate_version}/metrics.json"
            m["promoted_at"] = datetime.now(timezone.utc).isoformat()

    registry["active_version"] = candidate_version
    registry["updated_at"] = datetime.now(timezone.utc).isoformat()
    save_registry(artifacts_dir, registry)

    if sync_backend:
        sync_deployment_artifacts()

    return {
        "active_version": candidate_version,
        "previous_version": prev_active,
        "comparison": comparison,
    }


def rollback_model(
    artifacts_dir: Path,
    target_version: str | None = None,
    *,
    sync_backend: bool = False,
) -> dict[str, Any]:
    registry = bootstrap_registry_if_missing(artifacts_dir)
    current_active = registry.get("active_version")

    if target_version is None:
        archived = [m for m in registry["models"] if m["status"] == "archived" and m["version"] != current_active]
        if not archived:
            raise RuntimeError("No archived model version available for rollback.")
        target_entry = archived[-1]
        target_version = str(target_entry["version"])
    else:
        target_entry = next((m for m in registry["models"] if m["version"] == target_version), None)
        if not target_entry:
            raise KeyError(f"Target rollback version '{target_version}' not found in registry.")

    target_model = artifacts_dir / target_entry["artifact_rel_path"]
    if not target_model.exists():
        raise FileNotFoundError(f"Archived model artifact missing: {target_model}")

    expected_sha = target_entry.get("sha256")
    actual_sha = sha256_file(target_model)
    if expected_sha and actual_sha != expected_sha:
        raise RuntimeError(f"Checksum mismatch for rollback version {target_version}: {actual_sha} != {expected_sha}")

    shutil.copy2(target_model, artifacts_dir / "model.joblib")
    if target_entry.get("metrics_rel_path"):
        target_metrics = artifacts_dir / str(target_entry["metrics_rel_path"])
        if target_metrics.exists():
            shutil.copy2(target_metrics, artifacts_dir / "metrics.json")

    for m in registry["models"]:
        if m["version"] == current_active and m["status"] == "active":
            m["status"] = "rolled_back"
        elif m["version"] == target_version:
            m["status"] = "active"
            m["restored_at"] = datetime.now(timezone.utc).isoformat()

    registry["active_version"] = target_version
    registry["updated_at"] = datetime.now(timezone.utc).isoformat()
    save_registry(artifacts_dir, registry)

    if sync_backend:
        sync_deployment_artifacts()

    return {
        "restored_version": target_version,
        "rolled_back_version": current_active,
        "sha256": actual_sha,
    }
