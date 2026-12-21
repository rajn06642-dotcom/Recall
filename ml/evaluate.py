"""Evaluate Ebbinghaus baseline vs LogisticRegression vs GradientBoosting.

Reports ROC-AUC, Brier Score, Expected Calibration Error (ECE), and explicit
no-leakage diagnostics on the chronological time-based test split.
Saves calibration plot to `ml/artifacts/calibration_plot.png`.

Usage:
    python -m ml.evaluate
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.generate_synthetic import ARTIFACTS_DIR, DEFAULT_OUTPUT, FEATURE_COLUMNS
from ml.train import compute_ece, load_time_split, run_leakage_audit

PLOT_PATH = ARTIFACTS_DIR / "calibration_plot.png"


def evaluate_models(csv_path: Path = DEFAULT_OUTPUT, plot_path: Path = PLOT_PATH) -> Path:
    train_df, test_df = load_time_split(csv_path)
    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df["recalled_correctly"].astype(int).to_numpy()
    X_test = test_df[FEATURE_COLUMNS]
    y_test = test_df["recalled_correctly"].astype(int).to_numpy()

    print("=== Time-Based Split ===")
    print(f"Train rows: {len(train_df)} (up to {train_df['event_date'].max()})")
    print(f"Test rows:  {len(test_df)} (from {test_df['event_date'].min()})")

    print("\n=== No-Leakage Audit ===")
    leakage = run_leakage_audit(pd.concat([train_df, test_df], ignore_index=True))
    print(f"Max single-feature AUC: {leakage['max_single_feature_auc']} ({leakage['strongest_single_feature']})")
    print(f"Ebbinghaus >=0.5 exact match accuracy: {leakage['ebbinghaus_threshold_accuracy']}")
    print(f"Mixed-outcome feature groups: {leakage['mixed_outcome_feature_groups']}")
    print(f"Stochastic target verified: {leakage['stochastic_target_verified']}")

    preds = {
        "Ebbinghaus Baseline": test_df["ebbinghaus_baseline"].clip(0.0, 1.0).to_numpy(),
    }

    lr = Pipeline(
        [("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))]
    ).fit(X_train, y_train)
    preds["Logistic Regression"] = lr.predict_proba(X_test)[:, 1]

    gbm = GradientBoostingClassifier(
        n_estimators=160, learning_rate=0.05, max_depth=3, subsample=0.85, random_state=42
    ).fit(X_train, y_train)
    preds["Gradient Boosting"] = gbm.predict_proba(X_test)[:, 1]

    plt.figure(figsize=(8, 6))
    plt.plot([0, 1], [0, 1], linestyle="--", color="#64748b", label="Perfectly calibrated")

    print("\n| Model | ROC-AUC | Brier Score | ECE (Calibration Error) |")
    print("|---|---:|---:|---:|")
    colors = {
        "Ebbinghaus Baseline": "#dc2626",
        "Logistic Regression": "#2563eb",
        "Gradient Boosting": "#16a34a",
    }
    for name, probs in preds.items():
        auc = roc_auc_score(y_test, probs)
        brier = brier_score_loss(y_test, probs)
        ece = compute_ece(y_test, probs)
        print(f"| {name} | {auc:.4f} | {brier:.4f} | {ece:.4f} |")
        prob_true, prob_pred = calibration_curve(y_test, probs, n_bins=10, strategy="uniform")
        plt.plot(
            prob_pred,
            prob_true,
            marker="o",
            linewidth=2,
            color=colors[name],
            label=f"{name} (AUC={auc:.3f}, Brier={brier:.3f}, ECE={ece:.3f})",
        )

    plt.title("Retention Probability Calibration (Chronological Test Set)")
    plt.xlabel("Mean Predicted Recall Probability")
    plt.ylabel("Observed Recall Frequency")
    plt.xlim(0, 1)
    plt.ylim(0, 1)
    plt.grid(alpha=0.25)
    plt.legend(loc="upper left", fontsize=9)
    plt.tight_layout()

    plot_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(plot_path, dpi=150)
    plt.close()
    print(f"\nCalibration plot saved to: {plot_path}")
    return plot_path


if __name__ == "__main__":
    evaluate_models()
