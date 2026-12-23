# Knowledge Plus (Recall) — Baseline Metrics Report

**Generated:** 2026-12-23  
**Mode:** Phase 1 Baseline Capture (no application source modified).

---

## 1. Automated Test & Build Baselines

| Check | Command | Result | Duration |
|---|---|---|---:|
| Backend `pytest` suite | `.venv/Scripts/python.exe -m pytest backend/tests -v --tb=short` | **65 passed, 0 failed** | 16.37s |
| Frontend production build | `cd frontend && npm run build` | **Built cleanly (61 assets)** | 25.36s |

---

## 2. Synthetic Dataset Profile (`ml/artifacts/synthetic_dataset.csv`)

- **Rows:** `7,165`
- **Columns (13):** `learner_id`, `topic_id`, `event_date`, `days_since_last_review`, `review_count`, `mean_interval_days`, `last_quiz_score`, `quiz_score_trend`, `difficulty`, `self_rating_minus_score`, `cramming_flag`, `ebbinghaus_baseline`, `recalled_correctly`
- **Missing values:** `0` across all 13 columns
- **Target balance (`recalled_correctly`):** `1` (Recalled) = `52.24%` (`0.5224`), `0` (Forgot) = `47.76%` (`0.4776`)
- **Chronological split:** `train_rows = 5,373` (up to `2026-09-23`), `test_rows = 1,792` (from `2026-09-23`)
- **Learner overlap (leakage finding P0-1):** `train_students = 200`, `test_students = 195` (97.5% of test students appear in training).

### Feature Summary Statistics (`n = 7,165`)

| Feature | Mean | Std | Min | Median (50%) | Max |
|---|---:|---:|---:|---:|---:|
| `days_since_last_review` | 7.780 | 6.720 | 0.500 | 6.000 | 27.000 |
| `review_count` | 2.877 | 1.480 | 1.000 | 3.000 | 6.000 |
| `mean_interval_days` | 7.840 | 4.722 | 0.500 | 7.000 | 27.000 |
| `last_quiz_score` | 0.589 | 0.233 | 0.050 | 0.595 | 1.000 |
| `quiz_score_trend` | 0.005 | 0.225 | -0.950 | 0.000 | 0.918 |
| `difficulty` | 3.004 | 1.400 | 1.000 | 3.000 | 5.000 |
| `self_rating_minus_score` | 0.050 | 0.159 | -0.621 | 0.049 | 0.639 |
| `cramming_flag` | 0.346 | 0.476 | 0.000 | 0.000 | 1.000 |
| `ebbinghaus_baseline` | 0.669 | 0.269 | 0.007 | 0.738 | 0.997 |

---

## 3. Model Evaluation Baseline (`ml/artifacts/metrics.json`)

**Primary Saved Model:** `GradientBoosting-v1-20261220` (`n_estimators=160`, `learning_rate=0.05`, `max_depth=3`)

| Model | ROC-AUC | Brier Score | ECE | Accuracy | Precision | Recall (Class 1) | F1 Macro |
|---|---:|---:|---:|---:|---:|---:|---:|
| Forgetting-curve heuristic | 0.6777 | 0.2731 | 0.1998 | 0.6099 | 0.5774 | 0.8486 | 0.5845 |
| Logistic Regression | 0.7481 | 0.2048 | 0.0433 | 0.6892 | 0.6900 | 0.6983 | 0.6891 |
| **GradientBoosting** | **0.7538** | **0.2018** | **0.0193** | **0.6836** | **0.6874** | **0.6851** | **0.6836** |

### Confusion Matrix (GradientBoosting, `n = 1,792`, `labels=[0 (Forgot), 1 (Recalled)]`)
- `cm[0][0] = 605` (True Forgot), `cm[0][1] = 282` (Predicted Recalled, Actually Forgot)
- `cm[1][0] = 285` (Predicted Forgot, Actually Recalled), `cm[1][1] = 620` (True Recalled)
- **Forgot-class Recall:** `605 / (605 + 282) = 0.6821` (`68.2%`)
- **Recalled-class Recall:** `620 / (620 + 285) = 0.6851` (`68.5%`)

### Single-Feature Leakage Audit (from `metrics.json`)
- Strongest single feature: `last_quiz_score` (`AUC = 0.6597`)
- `stochastic_target_verified`: `true` (`mixed_outcome_feature_groups = 143`)

### Artifact Parity
- `ml/artifacts/model.joblib` == `backend/ml/artifacts/model.joblib` (`sha256: eaf5d455affb...`, `317,755` bytes)
- `ml/artifacts/metrics.json` == `backend/ml/artifacts/metrics.json` (`sha256: 6e43a3071275...`, `6,888` bytes)
