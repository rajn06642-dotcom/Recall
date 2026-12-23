# Knowledge Plus (Recall) — ML Model Comparison & Evaluation Report

**Selected Model:** `LogisticRegression-v2-20261223` (35 features, `StandardScaler` + L2 Logistic Regression)  
**Data Disclaimer:** **Synthetic data only (`7,166` simulated checkpoint rows across `200` synthetic learners). Never claim real-world student retention accuracy from synthetic data.**

---

## 1. Strict Learner-Disjoint Split Design
- **Train:** `3,760` rows (`105` learners) — model fitting & hyperparameter search
- **Validation / Calibration:** `1,269` rows (`35` learners) — model selection by Brier Score & sigmoid calibration check
- **Untouched Test:** `2,137` rows (`60` learners) — held out completely until final evaluation (`train ∩ val ∩ test = ∅` learners)

---

## 2. Model Comparison (Untouched Learner-Disjoint Test Set, `n = 2,137`)

| Model | ROC-AUC | PR-AUC | Brier Score | ECE | Accuracy | F1 Macro |
|---|---:|---:|---:|---:|---:|---:|
| Constant Baseline (Prior) | 0.5000 | 0.5587 | 0.2466 | 0.0045 | 0.5587 | 0.3585 |
| Ebbinghaus Mathematical Baseline | 0.7049 | 0.7246 | 0.2625 | 0.2042 | 0.6266 | 0.5534 |
| Adaptive Mathematical Model | 0.6986 | 0.7197 | 0.2691 | 0.2146 | 0.6238 | 0.5467 |
| **Logistic Regression (Selected)** | **0.7680** | **0.7908** | **0.1939** | **0.0228** | **0.7057** | **0.6943** |
| Random Forest | 0.7664 | 0.7899 | 0.1949 | 0.0293 | 0.7043 | 0.6965 |
| Gradient Boosting | 0.7629 | 0.7874 | 0.1959 | 0.0096 | 0.6996 | 0.6911 |
| HistGradientBoosting | 0.7611 | 0.7818 | 0.1967 | 0.0354 | 0.6982 | 0.6906 |
| Gradient Boosting (Calibrated) | 0.7629 | 0.7874 | 0.1962 | 0.0159 | 0.7010 | 0.6927 |
| Weighted Ensemble (0.25 LR + 0.75 GB) | 0.7665 | 0.7915 | 0.1945 | 0.0160 | 0.7047 | 0.6959 |

> **Selection Rationale:** `LogisticRegression` achieved the lowest Validation and Test Brier Score (`0.1939`, `95% CI: [0.1860, 0.2004]`), highest ROC-AUC (`0.7680`, `95% CI: [0.7501, 0.7870]`), virtually zero overfitting (`overfit_auc_gap = -0.0009`), smallest footprint (`2.3 KB`), and fastest 31-day curve inference (`3.691 ms`).

*(XGBoost and CatBoost were not evaluated because they are not installed in the environment and would add large unnecessary dependencies.)*

---

## 3. Rolling Temporal Validation, Ablation & Permutation Importance
- **Rolling Temporal Validation (3 expanding windows on `dev`):**
  - Fold 1 (`2,514` → `754` rows): `AUC = 0.7350`, `Brier = 0.2062`
  - Fold 2 (`3,268` → `755` rows): `AUC = 0.7766`, `Brier = 0.1905`
  - Fold 3 (`4,023` → `1,006` rows): `AUC = 0.7829`, `Brier = 0.1887`
- **Feature Ablation (GradientBoosting):**
  - 8 baseline features: `Test AUC = 0.7624`, `Test Brier = 0.1961`
  - 35 candidate features: `Test AUC = 0.7629`, `Test Brier = 0.1959`
- **Top Permutation Features (Val Brier Drop):**
  1. `pre_event_predicted_recall` (`+0.02608`)
  2. `cramming_flag` (`+0.00887`)
  3. `days_since_last_review` (`+0.00507`)
  4. `quiz_score_trend` (`+0.00387`)
  5. `study_consistency` (`+0.00334`)

---

## 4. Serving Integration & Calibration Plot
- **Monotonic Elapsed-Time Decay Layer:** `ml_service.predict_recall_curve()` scores all 31 days in one batched inference call and applies `running_min` monotonic decay so predicted recall never rises as elapsed time increases without a new review.
- **Calibration Plot:** Saved to [calibration_plot.png](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/ml/artifacts/calibration_plot.png).
- **Synced Artifacts:** `ml/artifacts/model.joblib` & `metrics.json` deterministically synced to `backend/ml/artifacts/`.
