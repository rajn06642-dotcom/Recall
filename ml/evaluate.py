"""Evaluate all retention models on the learner-disjoint test split and plot calibration."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss, roc_auc_score

from ml.generate_synthetic import ARTIFACTS_DIR, DEFAULT_OUTPUT
from ml.train import MODEL_PATH, METRICS_PATH, compute_ece, load_disjoint_splits, train_and_save

PLOT_PATH = ARTIFACTS_DIR / "calibration_plot.png"


def evaluate_models(csv_path: Path = DEFAULT_OUTPUT, plot_path: Path = PLOT_PATH) -> Path:
    metrics = train_and_save(csv_path) if not METRICS_PATH.exists() else json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    _, _, test_df = load_disjoint_splits(csv_path)
    y_test = test_df["recalled_correctly"].astype(int).to_numpy()

    bundle = joblib.load(MODEL_PATH)
    model = bundle["model"]
    feat_cols = bundle["features"]
    primary_name = metrics.get("primary_model", "Selected Model")

    preds = {
        "Ebbinghaus Baseline": test_df["ebbinghaus_baseline"].clip(0.0, 1.0).to_numpy(),
        "Adaptive Mathematical": test_df["pre_event_predicted_recall"].clip(0.0, 1.0).to_numpy(),
        primary_name: model.predict_proba(test_df[feat_cols])[:, 1],
    }

    plt.figure(figsize=(8, 6))
    plt.plot([0, 1], [0, 1], linestyle="--", color="#64748b", label="Perfectly calibrated")
    colors = ["#dc2626", "#f59e0b", "#16a34a"]

    print("| Model | ROC-AUC | PR-AUC | Brier | ECE | Accuracy | F1 Macro |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for name, m in metrics.get("models", {}).items():
        print(
            f"| {name} | {m['roc_auc']:.4f} | {m['pr_auc']:.4f} | {m['brier_score']:.4f} | "
            f"{m['ece']:.4f} | {m['accuracy']:.4f} | {m['f1_macro']:.4f} |"
        )

    for (name, probs), col in zip(preds.items(), colors):
        auc = roc_auc_score(y_test, probs)
        brier = brier_score_loss(y_test, probs)
        ece = compute_ece(y_test, probs)
        prob_true, prob_pred = calibration_curve(y_test, probs, n_bins=10, strategy="uniform")
        plt.plot(prob_pred, prob_true, marker="o", linewidth=2, color=col, label=f"{name} (AUC={auc:.3f}, Brier={brier:.3f}, ECE={ece:.3f})")

    plt.title("Retention Probability Calibration (Learner-Disjoint Synthetic Test Set)")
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
