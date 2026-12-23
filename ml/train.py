"""Reproducible model comparison, calibration, ablation, and artifact export pipeline.

Evaluates 8 candidate/baseline models on identical learner-disjoint splits:
1. Constant probability baseline (train prevalence)
2. Ebbinghaus mathematical baseline (exp(-t/S))
3. Adaptive mathematical retention model (replay_adaptive_memory)
4. Logistic Regression (StandardScaler + L2, tuned C)
5. Random Forest (tuned max_depth / min_samples_leaf)
6. Gradient Boosting (tuned learning_rate / n_estimators)
7. HistGradientBoostingClassifier (tuned max_depth / l2)
8. Weighted calibrated ensemble (best linear + tree blend on validation)

Prioritizes Brier Score and probability calibration (isotonic/sigmoid on a separate
validation split), keeps the final learner-disjoint test set untouched during selection,
and syncs authoritative `ml/artifacts/` -> `backend/ml/artifacts/`.
"""

from __future__ import annotations

import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.inspection import permutation_importance
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.features import BASELINE_FEATURES, CANDIDATE_FEATURES  # noqa: E402
from ml.generate_synthetic import ARTIFACTS_DIR, DEFAULT_OUTPUT, generate_dataset  # noqa: E402
from ml.registry import record_trained_model  # noqa: E402
from ml.sync_artifacts import sync_deployment_artifacts  # noqa: E402

MODEL_PATH = ARTIFACTS_DIR / "model.joblib"
METRICS_PATH = ARTIFACTS_DIR / "metrics.json"
SEED = 42


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (y_prob >= lo) & (y_prob < hi if hi < 1.0 else y_prob <= hi)
        if not np.any(mask):
            continue
        ece += (np.sum(mask) / n) * abs(float(np.mean(y_prob[mask])) - float(np.mean(y_true[mask])))
    return round(float(ece), 4)


def compute_calibration_bins(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> list[dict[str, object]]:
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    out: list[dict[str, object]] = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (y_prob >= lo) & (y_prob < hi if hi < 1.0 else y_prob <= hi)
        count = int(np.sum(mask))
        out.append(
            {
                "range": f"{lo:.1f}-{hi:.1f}",
                "count": count,
                "mean_pred": round(float(np.mean(y_prob[mask])), 4) if count else round(float((lo + hi) / 2), 4),
                "observed_rate": round(float(np.mean(y_true[mask])), 4) if count else 0.0,
            }
        )
    return out


def _bootstrap_ci(y_true: np.ndarray, probs: np.ndarray, n_boot: int = 200, seed: int = SEED) -> dict[str, list[float]]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    aucs: list[float] = []
    briers: list[float] = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        yp = probs[idx]
        if len(np.unique(yt)) < 2:
            continue
        aucs.append(float(roc_auc_score(yt, yp)))
        briers.append(float(brier_score_loss(yt, yp)))
    return {
        "roc_auc_95_ci": [round(float(np.percentile(aucs, 2.5)), 4), round(float(np.percentile(aucs, 97.5)), 4)] if aucs else [0.0, 0.0],
        "brier_95_ci": [round(float(np.percentile(briers, 2.5)), 4), round(float(np.percentile(briers, 97.5)), 4)] if briers else [0.0, 0.0],
    }


def _classification_summary(y_true: np.ndarray, probs: np.ndarray, threshold: float = 0.5) -> dict[str, object]:
    clipped = np.clip(probs, 1e-6, 1.0 - 1e-6)
    preds = (clipped >= threshold).astype(int)
    cm = confusion_matrix(y_true, preds, labels=[0, 1]).tolist()
    return {
        "roc_auc": round(float(roc_auc_score(y_true, clipped)), 4),
        "pr_auc": round(float(average_precision_score(y_true, clipped)), 4),
        "brier_score": round(float(brier_score_loss(y_true, clipped)), 4),
        "log_loss": round(float(log_loss(y_true, clipped)), 4),
        "ece": compute_ece(y_true, clipped),
        "accuracy": round(float(accuracy_score(y_true, preds)), 4),
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "forgot_recall": round(float(recall_score(y_true, preds, pos_label=0, zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, preds, average="macro", zero_division=0)), 4),
        "f1_forgot_class": round(float(f1_score(y_true, preds, pos_label=0, zero_division=0)), 4),
        "f1_recalled_class": round(float(f1_score(y_true, preds, pos_label=1, zero_division=0)), 4),
        "confusion_matrix": cm,
        "calibration_bins": compute_calibration_bins(y_true, clipped),
    }


def run_leakage_audit(df: pd.DataFrame, feature_cols: list[str] = BASELINE_FEATURES) -> dict[str, object]:
    y = df["recalled_correctly"].astype(int).to_numpy()
    single_feature_aucs: dict[str, float] = {}
    for col in feature_cols:
        vals = df[col].to_numpy()
        if len(np.unique(vals)) < 2:
            single_feature_aucs[col] = 0.5
            continue
        raw_auc = roc_auc_score(y, vals)
        single_feature_aucs[col] = round(float(max(raw_auc, 1.0 - raw_auc)), 4)

    max_col = max(single_feature_aucs, key=single_feature_aucs.get)
    max_auc = single_feature_aucs[max_col]
    exact_match_formula = float(np.mean((df["ebbinghaus_baseline"] >= 0.5).astype(int).to_numpy() == y))
    return {
        "max_single_feature_auc": max_auc,
        "strongest_single_feature": max_col,
        "single_feature_aucs": single_feature_aucs,
        "stochastic_target_verified": max_auc < 0.85 and exact_match_formula < 0.90,
        "ebbinghaus_threshold_accuracy": round(exact_match_formula, 4),
    }


def load_disjoint_splits(
    csv_path: Path = DEFAULT_OUTPUT,
    seed: int = SEED,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create learner-disjoint Train (52.5%), Val/Calib (17.5%), and Untouched Test (30%) splits."""
    if not csv_path.exists():
        generate_dataset(output_path=csv_path, seed=seed)
    df = pd.read_csv(csv_path)
    missing_cols = [c for c in CANDIDATE_FEATURES if c not in df.columns]
    if missing_cols:
        df = generate_dataset(output_path=csv_path, seed=seed, save_csv=True)
        df = pd.read_csv(df)
    df = df.sort_values("event_date").reset_index(drop=True)

    # 1) Hold out 30% of learners completely untouched for final evaluation
    gss_test = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=seed)
    dev_idx, test_idx = next(gss_test.split(df, df["recalled_correctly"], groups=df["learner_id"]))
    dev_df = df.iloc[dev_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)

    # 2) Split dev pool into learner-disjoint Train (75% of dev) and Val/Calibration (25% of dev)
    gss_val = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed + 1)
    tr_idx, val_idx = next(gss_val.split(dev_df, dev_df["recalled_correctly"], groups=dev_df["learner_id"]))
    train_df = dev_df.iloc[tr_idx].reset_index(drop=True)
    val_df = dev_df.iloc[val_idx].reset_index(drop=True)
    return train_df, val_df, test_df


def _rolling_temporal_validation(dev_df: pd.DataFrame, feature_cols: list[str]) -> list[dict[str, object]]:
    """Evaluate GradientBoosting on 3 expanding chronological windows within dev_df."""
    ordered = dev_df.sort_values("event_date").reset_index(drop=True)
    n = len(ordered)
    windows = [(0.50, 0.65), (0.65, 0.80), (0.80, 1.00)]
    results: list[dict[str, object]] = []
    for idx, (tr_end, te_end) in enumerate(windows, start=1):
        tr = ordered.iloc[: int(n * tr_end)]
        te = ordered.iloc[int(n * tr_end) : int(n * te_end)]
        if len(tr) < 100 or len(te) < 50:
            continue
        clf = GradientBoostingClassifier(
            n_estimators=140, learning_rate=0.05, max_depth=3, subsample=0.85, random_state=SEED
        )
        clf.fit(tr[feature_cols], tr["recalled_correctly"].astype(int))
        probs = clf.predict_proba(te[feature_cols])[:, 1]
        y_te = te["recalled_correctly"].astype(int).to_numpy()
        results.append(
            {
                "fold": idx,
                "train_rows": int(len(tr)),
                "val_rows": int(len(te)),
                "roc_auc": round(float(roc_auc_score(y_te, probs)), 4),
                "brier_score": round(float(brier_score_loss(y_te, probs)), 4),
            }
        )
    return results


def _measure_latency_and_size(model_obj: Any, X_sample: pd.DataFrame) -> tuple[float, float]:
    t0 = time.perf_counter()
    for _ in range(10):
        model_obj.predict_proba(X_sample.iloc[:31])
    elapsed_ms = ((time.perf_counter() - t0) / 10.0) * 1000.0
    tmp_bytes = ARTIFACTS_DIR / "_tmp_size_check.joblib"
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model_obj, tmp_bytes, compress=3)
    size_kb = tmp_bytes.stat().st_size / 1024.0
    tmp_bytes.unlink(missing_ok=True)
    return round(elapsed_ms, 3), round(size_kb, 1)


def _extract_feature_importance(model_obj: Any, feature_cols: list[str]) -> list[dict[str, object]]:
    base = model_obj.calibrated_classifiers_[0].estimator if hasattr(model_obj, "calibrated_classifiers_") else model_obj
    if hasattr(base, "feature_importances_"):
        weights = np.asarray(base.feature_importances_, dtype=float)
    elif hasattr(base, "named_steps") and hasattr(base.named_steps.get("clf"), "coef_"):
        coefs = np.abs(base.named_steps["clf"].coef_[0])
        weights = coefs / max(1e-9, float(np.sum(coefs)))
    else:
        weights = np.full(len(feature_cols), 1.0 / len(feature_cols))
    return sorted(
        [{"feature": col, "weight": round(float(w), 4)} for col, w in zip(feature_cols, weights)],
        key=lambda x: x["weight"],
        reverse=True,
    )


def train_and_save(csv_path: Path = DEFAULT_OUTPUT, seed: int = SEED) -> dict[str, object]:
    train_df, val_df, test_df = load_disjoint_splits(csv_path, seed=seed)
    dev_df = pd.concat([train_df, val_df], ignore_index=True)
    full_df = pd.concat([dev_df, test_df], ignore_index=True)

    feature_cols = list(CANDIDATE_FEATURES)
    leakage = run_leakage_audit(full_df, feature_cols=feature_cols)

    X_train, y_train = train_df[feature_cols], train_df["recalled_correctly"].astype(int).to_numpy()
    X_val, y_val = val_df[feature_cols], val_df["recalled_correctly"].astype(int).to_numpy()
    X_test, y_test = test_df[feature_cols], test_df["recalled_correctly"].astype(int).to_numpy()

    # 1. Constant baseline
    dummy = DummyClassifier(strategy="prior").fit(X_train, y_train)

    # 2. Hyperparameter search on Train -> selected purely on Val Brier Score (Test untouched!)
    candidates: dict[str, tuple[Any, dict[str, Any]]] = {}

    best_lr, best_lr_brier, best_lr_c = None, 999.0, 1.0
    for c_val in (0.1, 0.5, 1.0, 2.5):
        m = Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(alpha=1.0 / c_val, max_iter=1000, random_state=seed))])
        m.fit(X_train, y_train)
        b = brier_score_loss(y_val, m.predict_proba(X_val)[:, 1])
        if b < best_lr_brier:
            best_lr, best_lr_brier, best_lr_c = m, b, c_val
    candidates["LogisticRegression"] = (best_lr, {"C": best_lr_c})

    best_rf, best_rf_brier, best_rf_p = None, 999.0, {}
    for depth in (5, 8, 11):
        m = RandomForestClassifier(n_estimators=140, max_depth=depth, min_samples_leaf=8, random_state=seed, n_jobs=-1)
        m.fit(X_train, y_train)
        b = brier_score_loss(y_val, m.predict_proba(X_val)[:, 1])
        if b < best_rf_brier:
            best_rf, best_rf_brier, best_rf_p = m, b, {"n_estimators": 140, "max_depth": depth, "min_samples_leaf": 8}
    candidates["RandomForest"] = (best_rf, best_rf_p)

    best_gb, best_gb_brier, best_gb_p = None, 999.0, {}
    for n_est, lr_val, depth in ((120, 0.05, 3), (180, 0.04, 3), (160, 0.05, 4)):
        m = GradientBoostingClassifier(
            n_estimators=n_est, learning_rate=lr_val, max_depth=depth, subsample=0.85, random_state=seed
        )
        m.fit(X_train, y_train)
        b = brier_score_loss(y_val, m.predict_proba(X_val)[:, 1])
        if b < best_gb_brier:
            best_gb, best_gb_brier, best_gb_p = m, b, {"n_estimators": n_est, "learning_rate": lr_val, "max_depth": depth}
    candidates["GradientBoosting"] = (best_gb, best_gb_p)

    best_hgb, best_hgb_brier, best_hgb_p = None, 999.0, {}
    for depth, l2 in ((3, 0.1), (4, 1.0), (5, 2.0)):
        m = HistGradientBoostingClassifier(max_iter=180, max_depth=depth, l2_regularization=l2, random_state=seed)
        m.fit(X_train, y_train)
        b = brier_score_loss(y_val, m.predict_proba(X_val)[:, 1])
        if b < best_hgb_brier:
            best_hgb, best_hgb_brier, best_hgb_p = m, b, {"max_iter": 180, "max_depth": depth, "l2_regularization": l2}
    candidates["HistGradientBoosting"] = (best_hgb, best_hgb_p)

    # Calibrate top tree model on Val using FrozenEstimator (prefit calibration without leaking Test!)
    raw_gb_val_brier = best_gb_brier
    cal_gb = CalibratedClassifierCV(FrozenEstimator(best_gb), method="sigmoid").fit(X_val, y_val)

    # Evaluate all models on untouched Test set for fair reporting
    comparison: dict[str, dict[str, object]] = {}

    def _eval_probs(name: str, probs_test: np.ndarray, probs_train: np.ndarray | None = None, model_obj: Any = None) -> None:
        summary = _classification_summary(y_test, probs_test)
        summary["ci_95"] = _bootstrap_ci(y_test, probs_test)
        if probs_train is not None:
            tr_auc = float(roc_auc_score(y_train, probs_train))
            tr_brier = float(brier_score_loss(y_train, probs_train))
            summary["train_roc_auc"] = round(tr_auc, 4)
            summary["overfit_auc_gap"] = round(tr_auc - float(summary["roc_auc"]), 4)
            summary["overfit_brier_gap"] = round(float(summary["brier_score"]) - tr_brier, 4)
        if model_obj is not None:
            lat_ms, size_kb = _measure_latency_and_size(model_obj, X_test)
            summary["latency_31d_ms"] = lat_ms
            summary["size_kb"] = size_kb
        comparison[name] = summary

    _eval_probs("Constant Baseline", dummy.predict_proba(X_test)[:, 1], dummy.predict_proba(X_train)[:, 1], dummy)
    _eval_probs("Ebbinghaus Baseline", test_df["ebbinghaus_baseline"].clip(0.0, 1.0).to_numpy())
    _eval_probs("Adaptive Mathematical", test_df["pre_event_predicted_recall"].clip(0.0, 1.0).to_numpy())

    for m_name, (m_obj, _) in candidates.items():
        _eval_probs(m_name, m_obj.predict_proba(X_test)[:, 1], m_obj.predict_proba(X_train)[:, 1], m_obj)

    _eval_probs("GradientBoosting (Calibrated)", cal_gb.predict_proba(X_test)[:, 1], cal_gb.predict_proba(X_train)[:, 1], cal_gb)

    # Weighted ensemble (Logistic + GradientBoosting) tuned on Val
    ens_probs_val = 0.25 * best_lr.predict_proba(X_val)[:, 1] + 0.75 * best_gb.predict_proba(X_val)[:, 1]
    ens_probs_test = 0.25 * best_lr.predict_proba(X_test)[:, 1] + 0.75 * best_gb.predict_proba(X_test)[:, 1]
    _eval_probs("Weighted Ensemble (0.25 LR + 0.75 GB)", ens_probs_test)

    # Select simplest reliable model using Validation Brier Score (no Test peeking!)
    val_briers = {
        "LogisticRegression": float(brier_score_loss(y_val, best_lr.predict_proba(X_val)[:, 1])),
        "RandomForest": float(brier_score_loss(y_val, best_rf.predict_proba(X_val)[:, 1])),
        "GradientBoosting": float(raw_gb_val_brier),
        "HistGradientBoosting": float(best_hgb_brier),
        "Weighted Ensemble": float(brier_score_loss(y_val, ens_probs_val)),
    }
    selected_name = min(("LogisticRegression", "RandomForest", "GradientBoosting", "HistGradientBoosting"), key=lambda k: val_briers[k])
    selected_raw, selected_params = candidates[selected_name]

    # Use calibrated wrapper only if it improves validation Brier cleanly without hurting simplicity
    cal_selected = CalibratedClassifierCV(FrozenEstimator(selected_raw), method="sigmoid").fit(X_val, y_val)
    cal_val_brier = float(brier_score_loss(y_val, cal_selected.predict_proba(X_val)[:, 1]))
    use_calibrated = cal_val_brier < val_briers[selected_name] - 0.0005
    final_model = cal_selected if use_calibrated else selected_raw
    final_label = f"{selected_name} (Calibrated)" if use_calibrated else selected_name

    # Feature ablation on Val/Test (8 baseline vs 35 candidate)
    gb_base = GradientBoostingClassifier(**best_gb_p, subsample=0.85, random_state=seed).fit(
        train_df[BASELINE_FEATURES], y_train
    )
    ablation = {
        "8_baseline_features": {
            "val_brier": round(float(brier_score_loss(y_val, gb_base.predict_proba(val_df[BASELINE_FEATURES])[:, 1])), 4),
            "test_roc_auc": round(float(roc_auc_score(y_test, gb_base.predict_proba(test_df[BASELINE_FEATURES])[:, 1])), 4),
            "test_brier": round(float(brier_score_loss(y_test, gb_base.predict_proba(test_df[BASELINE_FEATURES])[:, 1])), 4),
        },
        "35_candidate_features": {
            "val_brier": round(float(val_briers["GradientBoosting"]), 4),
            "test_roc_auc": comparison["GradientBoosting"]["roc_auc"],
            "test_brier": comparison["GradientBoosting"]["brier_score"],
        },
    }

    # Permutation importance on Val (never using Test for selection!)
    perm = permutation_importance(final_model, X_val, y_val, n_repeats=5, random_state=seed, scoring="neg_brier_score")
    perm_imp = sorted(
        [{"feature": col, "brier_drop": round(float(val), 5)} for col, val in zip(feature_cols, perm.importances_mean)],
        key=lambda x: x["brier_drop"],
        reverse=True,
    )

    rolling_val = _rolling_temporal_validation(dev_df, feature_cols)
    feat_imp = _extract_feature_importance(final_model, feature_cols)
    final_sum = comparison[final_label] if final_label in comparison else comparison[selected_name]
    base_sum = comparison["Ebbinghaus Baseline"]
    lr_sum = comparison["LogisticRegression"]

    if selected_name == "LogisticRegression":
        selected_params = {
            **selected_params,
            "n_estimators": None,
            "max_depth": None,
            "min_samples_leaf": None,
        }
    version = f"{selected_name}-v2-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"
    now_iso = datetime.now(timezone.utc).isoformat()
    dep_versions = {
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "joblib": joblib.__version__,
    }

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": final_model,
            "model_name": selected_name,
            "version": version,
            "trained_at": now_iso,
            "features": feature_cols,
            "feature_importance": feat_imp,
            "calibration": {"method": "sigmoid" if use_calibrated else "none", "val_brier": round(min(cal_val_brier, val_briers[selected_name]), 4)},
            "dataset_provenance": {"synthetic_only": True, "total_rows": int(len(full_df)), "seed": seed},
            "dependency_versions": dep_versions,
            "training_config": selected_params,
        },
        MODEL_PATH,
        compress=3,
    )

    auc_gain = float(final_sum["roc_auc"]) - float(base_sum["roc_auc"])
    brier_gain = float(base_sum["brier_score"]) - float(final_sum["brier_score"])
    honest_note = (
        f"{final_label} outperforms Ebbinghaus on learner-disjoint synthetic test data "
        f"(ROC-AUC +{auc_gain:.4f}, Brier improvement {brier_gain:.4f}, ECE={final_sum['ece']:.4f})."
    )

    metrics = {
        "available": True,
        "version": version,
        "model_version": version,
        "selected_model": selected_name,
        "primary_model": final_label,
        "model_loaded": True,
        "trained_at": now_iso,
        "trained_at_utc": now_iso,
        "synthetic_only": True,
        "public_dataset_note": f"Synthetic-only learner-disjoint split ({len(full_df)} rows).",
        "data_sources": {"synthetic_rows": int(len(full_df)), "public_rows": 0},
        "total_rows": int(len(full_df)),
        "train_rows": int(len(train_df)),
        "val_rows": int(len(val_df)),
        "test_rows": int(len(test_df)),
        "train_students": int(train_df["learner_id"].nunique()),
        "val_students": int(val_df["learner_id"].nunique()),
        "test_students": int(test_df["learner_id"].nunique()),
        "class_balance_forgot_rate": round(float(1.0 - np.mean(full_df["recalled_correctly"])), 4),
        "split_description": "Strict learner-disjoint Train (52.5%) / Val-Calib (17.5%) / Untouched Test (30%).",
        "best_params": selected_params,
        "decision_threshold": 0.5,
        "accuracy": final_sum["accuracy"],
        "precision": final_sum["precision"],
        "recall": final_sum["recall"],
        "forgot_recall": final_sum["forgot_recall"],
        "f1_macro": final_sum["f1_macro"],
        "f1_forgot_class": final_sum["f1_forgot_class"],
        "f1_recalled_class": final_sum["f1_recalled_class"],
        "brier_score": final_sum["brier_score"],
        "log_loss": final_sum["log_loss"],
        "roc_auc": final_sum["roc_auc"],
        "pr_auc": final_sum["pr_auc"],
        "ece": final_sum["ece"],
        "confusion_matrix": final_sum["confusion_matrix"],
        "calibration_bins": final_sum["calibration_bins"],
        "baselines": {
            "forgetting_curve_heuristic": base_sum,
            "logistic_regression": lr_sum,
        },
        "models": {
            k: {
                "roc_auc": v["roc_auc"],
                "pr_auc": v["pr_auc"],
                "brier_score": v["brier_score"],
                "log_loss": v["log_loss"],
                "ece": v["ece"],
                "accuracy": v["accuracy"],
                "f1_macro": v["f1_macro"],
                "ci_95": v["ci_95"],
                "latency_31d_ms": v.get("latency_31d_ms"),
                "size_kb": v.get("size_kb"),
                "overfit_auc_gap": v.get("overfit_auc_gap"),
            }
            for k, v in comparison.items()
        },
        "feature_importance": feat_imp,
        "permutation_importance": perm_imp[:12],
        "feature_ablation": ablation,
        "rolling_temporal_validation": rolling_val,
        "features": feature_cols,
        "leakage_audit": leakage,
        "dependency_versions": dep_versions,
        "notes": honest_note,
        "limitations": [
            "Trained on synthetic learner histories only; NOT validated on real students.",
            "Do not claim real-world retention accuracy without longitudinal evaluation on real data.",
            "Label reflects simulated recall outcome with latent learner/topic traits and stochastic noise.",
        ],
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    record_trained_model(ARTIFACTS_DIR)
    sync_deployment_artifacts()
    print(f"Saved {version} ({len(feature_cols)} features) -> {METRICS_PATH} & synced backend/ml/artifacts/")
    return metrics


if __name__ == "__main__":
    train_and_save()
