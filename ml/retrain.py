"""Offline model retraining, candidate comparison, gated promotion, and rollback CLI.

Commands:
    python ml/retrain.py status
    python ml/retrain.py retrain --synthetic-events 12000 [--real-jsonl path/to/consented.jsonl]
    python ml/retrain.py compare --version <candidate_version> [--eval-jsonl path/to/eval.jsonl]
    python ml/retrain.py promote --version <candidate_version> [--eval-jsonl path/to/eval.jsonl]
    python ml/retrain.py rollback [--to-version <version>]

Never automatically promotes a newly trained candidate model. Requires validation
against the active model before promotion, and keeps synthetic vs real_consented
datasets strictly labeled.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.features import CANDIDATE_FEATURES  # noqa: E402
from ml.generate_synthetic import ARTIFACTS_DIR, generate_dataset  # noqa: E402
from ml.registry import (  # noqa: E402
    _compute_ece,
    compare_candidate_against_active,
    load_registry,
    promote_candidate,
    register_candidate,
    rollback_model,
)

SEED = 42


def load_training_dataset(
    *,
    synthetic_events: int = 12000,
    real_jsonl: Path | None = None,
    seed: int = SEED,
) -> tuple[pd.DataFrame, str]:
    """Load synthetic and/or consented real rows with explicit provenance labeling."""
    frames: list[pd.DataFrame] = []
    sources: list[str] = []

    if synthetic_events > 0:
        n_histories = max(50, int(synthetic_events) // 5)
        syn_df = generate_dataset(n_histories=n_histories, seed=seed, save_csv=False)
        assert isinstance(syn_df, pd.DataFrame)
        syn_df["data_source"] = "synthetic"
        frames.append(syn_df)
        sources.append("synthetic")

    if real_jsonl is not None:
        rows = [json.loads(line) for line in real_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
        if rows:
            real_df = pd.DataFrame(rows)
            if (real_df.get("data_source") != "real_consented").any():
                raise ValueError("Refusing real training data without explicit data_source='real_consented'.")
            if "learner_id" not in real_df.columns and "learner_pseudonym" in real_df.columns:
                real_df["learner_id"] = real_df["learner_pseudonym"]
            frames.append(real_df)
            sources.append("real_consented")

    if not frames:
        raise ValueError("No training data provided (specify --synthetic-events > 0 or --real-jsonl).")

    combined = pd.concat(frames, ignore_index=True)
    provenance = "+".join(sources)
    return combined, provenance


def _split_learner_disjoint(df: pd.DataFrame, seed: int = SEED) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    groups = df["learner_id"].astype(str)
    gss1 = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=seed)
    train_val_idx, test_idx = next(gss1.split(df, df["recalled_correctly"], groups))
    train_val_df = df.iloc[train_val_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)

    gss2 = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=seed + 1)
    tr_idx, val_idx = next(gss2.split(train_val_df, train_val_df["recalled_correctly"], train_val_df["learner_id"].astype(str)))
    return train_val_df.iloc[tr_idx].reset_index(drop=True), train_val_df.iloc[val_idx].reset_index(drop=True), test_df


def retrain_candidate(
    *,
    artifacts_dir: Path = ARTIFACTS_DIR,
    synthetic_events: int = 12000,
    real_jsonl: Path | None = None,
    candidate_version: str | None = None,
    model_family: str = "logistic_regression",
    seed: int = SEED,
) -> dict[str, Any]:
    """Train and register a candidate model WITHOUT promoting it to active."""
    df, provenance = load_training_dataset(
        synthetic_events=synthetic_events,
        real_jsonl=real_jsonl,
        seed=seed,
    )
    features = [f for f in CANDIDATE_FEATURES if f in df.columns]
    train_df, val_df, test_df = _split_learner_disjoint(df, seed=seed)

    X_train, y_train = train_df[features], train_df["recalled_correctly"].to_numpy(dtype=int)
    X_val, y_val = val_df[features], val_df["recalled_correctly"].to_numpy(dtype=int)
    X_test, y_test = test_df[features], test_df["recalled_correctly"].to_numpy(dtype=int)

    if model_family == "gradient_boosting":
        base = GradientBoostingClassifier(n_estimators=100, learning_rate=0.05, max_depth=3, random_state=seed)
    else:
        base = Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(alpha=2.0, max_iter=1000, random_state=seed))])

    base.fit(X_train, y_train)
    calibrator = CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid")
    calibrator.fit(X_val, y_val)

    probs = calibrator.predict_proba(X_test)[:, 1]
    brier = round(float(brier_score_loss(y_test, probs)), 4)
    ll = round(float(log_loss(y_test, np.clip(probs, 1e-6, 1 - 1e-6))), 4)
    auc = round(float(roc_auc_score(y_test, probs)), 4) if len(np.unique(y_test)) > 1 else None
    ece = _compute_ece(y_test, probs)

    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    version = candidate_version or f"{model_family}-cand-{ts_tag}"
    cand_dir = artifacts_dir / "candidates" / version
    cand_dir.mkdir(parents=True, exist_ok=True)

    # Save reference feature stats for live drift monitoring
    ref_stats = {
        col: {
            "mean": round(float(train_df[col].mean()), 4),
            "std": round(float(train_df[col].std(ddof=0)), 4),
        }
        for col in features
    }

    metrics = {
        "selected_model": version,
        "model_family": model_family,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "data_source": provenance,
        "synthetic_only": provenance == "synthetic",
        "n_train": int(len(train_df)),
        "n_val": int(len(val_df)),
        "n_test": int(len(test_df)),
        "brier_score": brier,
        "log_loss": ll,
        "roc_auc": auc,
        "ece": ece,
        "feature_reference_stats": ref_stats,
    }

    joblib.dump(
        {"model": calibrator, "version": version, "features": features, "trained_at": metrics["trained_at"]},
        cand_dir / "model.joblib",
    )
    (cand_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    # Save candidate held-out test split for reproducible comparison
    test_path = cand_dir / "heldout_test.parquet"
    try:
        test_df.to_parquet(test_path, index=False)
    except Exception:
        test_df.to_csv(cand_dir / "heldout_test.csv", index=False)

    entry = register_candidate(
        artifacts_dir,
        cand_dir,
        version=version,
        data_source=provenance,
        metrics=metrics,
    )
    return {"candidate": entry, "metrics": metrics, "candidate_dir": str(cand_dir)}


def _load_eval_df(eval_jsonl: Path | None, candidate_version: str | None, artifacts_dir: Path) -> pd.DataFrame:
    if eval_jsonl is not None:
        rows = [json.loads(line) for line in eval_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
        return pd.DataFrame(rows)
    if candidate_version:
        cand_csv = artifacts_dir / "candidates" / candidate_version / "heldout_test.csv"
        if cand_csv.exists():
            return pd.read_csv(cand_csv)
    df = generate_dataset(n_histories=800, seed=SEED + 99, save_csv=False)
    assert isinstance(df, pd.DataFrame)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Knowledge Plus Model Retraining & Registry CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Show active, candidate, and archived models")

    p_ret = sub.add_parser("retrain", help="Train a candidate model without auto-promoting")
    p_ret.add_argument("--synthetic-events", type=int, default=12000)
    p_ret.add_argument("--real-jsonl", type=Path, default=None)
    p_ret.add_argument("--version", type=str, default=None)
    p_ret.add_argument("--family", choices=["logistic_regression", "gradient_boosting"], default="logistic_regression")

    p_cmp = sub.add_parser("compare", help="Compare a candidate model against the active model")
    p_cmp.add_argument("--version", required=True)
    p_cmp.add_argument("--eval-jsonl", type=Path, default=None)

    p_pro = sub.add_parser("promote", help="Promote a validated candidate to active and sync to backend")
    p_pro.add_argument("--version", required=True)
    p_pro.add_argument("--eval-jsonl", type=Path, default=None)
    p_pro.add_argument("--force", action="store_true")

    p_rb = sub.add_parser("rollback", help="Roll back active model to a previous archived version")
    p_rb.add_argument("--to-version", type=str, default=None)

    args = parser.parse_args()

    if args.command == "status":
        print(json.dumps(load_registry(ARTIFACTS_DIR), indent=2))
    elif args.command == "retrain":
        res = retrain_candidate(
            artifacts_dir=ARTIFACTS_DIR,
            synthetic_events=args.synthetic_events,
            real_jsonl=args.real_jsonl,
            candidate_version=args.version,
            model_family=args.family,
        )
        print(json.dumps(res, indent=2))
    elif args.command == "compare":
        eval_df = _load_eval_df(args.eval_jsonl, args.version, ARTIFACTS_DIR)
        res = compare_candidate_against_active(ARTIFACTS_DIR, args.version, eval_df)
        print(json.dumps(res, indent=2))
    elif args.command == "promote":
        eval_df = _load_eval_df(args.eval_jsonl, args.version, ARTIFACTS_DIR)
        res = promote_candidate(ARTIFACTS_DIR, args.version, eval_df=eval_df, force=args.force, sync_backend=True)
        print(json.dumps(res, indent=2))
    elif args.command == "rollback":
        res = rollback_model(ARTIFACTS_DIR, target_version=args.to_version, sync_backend=True)
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
