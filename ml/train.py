"""Train retention classifiers with a strict chronological (time-based) split.

Exports both our existing metrics keys (roc_auc, brier_score, ece, leakage_audit,
notes, limitations) AND the full KnowledgePulse `metrics_snapshot.json` shape:
accuracy, precision, recall, f1_macro, confusion_matrix, calibration_bins,
feature_importance, baselines (forgetting_curve_heuristic, logistic_regression),
synthetic_only=true.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.generate_synthetic import (
    ARTIFACTS_DIR,
    DEFAULT_OUTPUT,
    FEATURE_COLUMNS,
    generate_dataset,
)

MODEL_PATH = ARTIFACTS_DIR / "model.joblib"
METRICS_PATH = ARTIFACTS_DIR / "metrics.json"


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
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


def _classification_summary(y_true: np.ndarray, probs: np.ndarray, threshold: float = 0.5) -> dict[str, object]:
    preds = (probs >= threshold).astype(int)
    cm = confusion_matrix(y_true, preds, labels=[0, 1]).tolist()
    return {
        "roc_auc": round(float(roc_auc_score(y_true, probs)), 4),
        "brier_score": round(float(brier_score_loss(y_true, probs)), 4),
        "ece": compute_ece(y_true, probs),
        "accuracy": round(float(accuracy_score(y_true, preds)), 4),
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, preds, average="macro", zero_division=0)), 4),
        "f1_forgot_class": round(float(f1_score(y_true, preds, pos_label=0, zero_division=0)), 4),
        "f1_recalled_class": round(float(f1_score(y_true, preds, pos_label=1, zero_division=0)), 4),
        "confusion_matrix": cm,
        "calibration_bins": compute_calibration_bins(y_true, probs),
    }


def run_leakage_audit(df: pd.DataFrame) -> dict[str, object]:
    y = df["recalled_correctly"].astype(int).to_numpy()
    single_feature_aucs: dict[str, float] = {}
    for col in FEATURE_COLUMNS:
        raw_auc = roc_auc_score(y, df[col].to_numpy())
        single_feature_aucs[col] = round(float(max(raw_auc, 1.0 - raw_auc)), 4)

    max_col = max(single_feature_aucs, key=single_feature_aucs.get)
    max_auc = single_feature_aucs[max_col]
    rounded = df[FEATURE_COLUMNS].round(1).copy()
    rounded["_y"] = y
    mixed_groups = int((rounded.groupby(FEATURE_COLUMNS)["_y"].nunique() > 1).sum())
    exact_match_formula = float(np.mean((df["ebbinghaus_baseline"] >= 0.5).astype(int).to_numpy() == y))
    return {
        "max_single_feature_auc": max_auc,
        "strongest_single_feature": max_col,
        "single_feature_aucs": single_feature_aucs,
        "stochastic_target_verified": max_auc < 0.85 and exact_match_formula < 0.90,
        "ebbinghaus_threshold_accuracy": round(exact_match_formula, 4),
        "mixed_outcome_feature_groups": mixed_groups,
    }


def load_time_split(csv_path: Path = DEFAULT_OUTPUT, train_frac: float = 0.75):
    if not csv_path.exists():
        generate_dataset(output_path=csv_path)
    df = pd.read_csv(csv_path).sort_values("event_date").reset_index(drop=True)
    cutoff_idx = int(len(df) * train_frac)
    return df.iloc[:cutoff_idx].copy(), df.iloc[cutoff_idx:].copy()


def _extract_feature_importance(name: str, model) -> list[dict[str, object]]:
    if name == "GradientBoosting":
        weights = model.feature_importances_
    else:
        coefs = np.abs(model.named_steps["clf"].coef_[0])
        weights = coefs / max(1e-9, np.sum(coefs))
    pairs = sorted(
        [{"feature": col, "weight": round(float(w), 4)} for col, w in zip(FEATURE_COLUMNS, weights)],
        key=lambda x: x["weight"],
        reverse=True,
    )
    return pairs


def train_and_save(csv_path: Path = DEFAULT_OUTPUT) -> dict[str, object]:
    train_df, test_df = load_time_split(csv_path)
    full_df = pd.concat([train_df, test_df], ignore_index=True)
    leakage = run_leakage_audit(full_df)

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df["recalled_correctly"].astype(int).to_numpy()
    X_test = test_df[FEATURE_COLUMNS]
    y_test = test_df["recalled_correctly"].astype(int).to_numpy()

    base_probs = test_df["ebbinghaus_baseline"].clip(0.0, 1.0).to_numpy()
    base_summary = _classification_summary(y_test, base_probs)

    lr = Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))])
    lr.fit(X_train, y_train)
    lr_summary = _classification_summary(y_test, lr.predict_proba(X_test)[:, 1])

    gbm = GradientBoostingClassifier(
        n_estimators=160, learning_rate=0.05, max_depth=3, subsample=0.85, random_state=42
    )
    gbm.fit(X_train, y_train)
    gbm_summary = _classification_summary(y_test, gbm.predict_proba(X_test)[:, 1])

    summaries = {"LogisticRegression": lr_summary, "GradientBoosting": gbm_summary}
    trained = {"LogisticRegression": lr, "GradientBoosting": gbm}
    best_name = max(summaries.keys(), key=lambda n: (summaries[n]["roc_auc"], -summaries[n]["brier_score"]))
    best_model = trained[best_name]
    best_sum = summaries[best_name]
    version = f"{best_name}-v1-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    feat_imp = _extract_feature_importance(best_name, best_model)

    auc_gain = best_sum["roc_auc"] - base_summary["roc_auc"]
    brier_gain = base_summary["brier_score"] - best_sum["brier_score"]
    honest_note = (
        f"{best_name} outperforms the Ebbinghaus baseline on this synthetic chronological test split "
        f"(ROC-AUC +{auc_gain:.4f}, Brier improvement {brier_gain:.4f}, ECE={best_sum['ece']:.4f})."
        if auc_gain > 0.02
        else f"{best_name} performs similarly to the Ebbinghaus baseline (ΔROC-AUC={auc_gain:+.4f})."
    )

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"model": best_model, "model_name": best_name, "version": version, "features": FEATURE_COLUMNS, "feature_importance": feat_imp},
        MODEL_PATH,
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    metrics = {
        "available": True,
        "version": version,
        "model_version": version,
        "selected_model": best_name,
        "primary_model": best_name,
        "model_loaded": True,
        "trained_at": now_iso,
        "trained_at_utc": now_iso,
        "synthetic_only": True,
        "public_dataset_note": "Synthetic-only training set (1,600 simulated learner-topic histories).",
        "data_sources": {"synthetic_rows": int(len(full_df)), "public_rows": 0},
        "total_rows": int(len(full_df)),
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "train_students": int(train_df["learner_id"].nunique()),
        "test_students": int(test_df["learner_id"].nunique()),
        "class_balance_forgot_rate": round(float(1.0 - np.mean(full_df["recalled_correctly"])), 4),
        "split_description": "Chronological time-based 75/25 split (zero future leakage).",
        "best_params": (
            {"n_estimators": 160, "learning_rate": 0.05, "max_depth": 3, "min_samples_leaf": 1}
            if best_name == "GradientBoosting"
            else {"max_iter": 1000}
        ),
        "decision_threshold": 0.5,
        "accuracy": best_sum["accuracy"],
        "precision": best_sum["precision"],
        "recall": best_sum["recall"],
        "f1_macro": best_sum["f1_macro"],
        "f1_forgot_class": best_sum["f1_forgot_class"],
        "f1_recalled_class": best_sum["f1_recalled_class"],
        "brier_score": best_sum["brier_score"],
        "roc_auc": best_sum["roc_auc"],
        "ece": best_sum["ece"],
        "confusion_matrix": best_sum["confusion_matrix"],
        "calibration_bins": best_sum["calibration_bins"],
        "baselines": {
            "forgetting_curve_heuristic": base_summary,
            "logistic_regression": lr_summary,
        },
        "feature_importance": feat_imp,
        "split": {
            "type": "chronological",
            "train_rows": int(len(train_df)),
            "test_rows": int(len(test_df)),
            "train_end_date": str(train_df["event_date"].max()),
            "test_start_date": str(test_df["event_date"].min()),
        },
        "features": FEATURE_COLUMNS,
        "models": {
            "Ebbinghaus Baseline": {"roc_auc": base_summary["roc_auc"], "brier_score": base_summary["brier_score"], "ece": base_summary["ece"]},
            "LogisticRegression": {"roc_auc": lr_summary["roc_auc"], "brier_score": lr_summary["brier_score"], "ece": lr_summary["ece"]},
            "GradientBoosting": {"roc_auc": gbm_summary["roc_auc"], "brier_score": gbm_summary["brier_score"], "ece": gbm_summary["ece"]},
        },
        "leakage_audit": leakage,
        "notes": honest_note,
        "limitations": [
            "Trained on synthetic learner histories only (1,600 simulated trajectories); NOT validated on real students.",
            "Do not claim real-world retention gains without longitudinal validation.",
            "Label reflects simulated recall outcome with latent learner/topic multipliers and logistic noise.",
            "Re-train on anonymized real learner logs before production use.",
        ],
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Saved extended metrics + model ({version}) -> {METRICS_PATH}")
    return metrics


if __name__ == "__main__":
    train_and_save()
