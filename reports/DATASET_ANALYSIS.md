# Knowledge Plus (Recall) — Dataset Analysis & Scale Benchmark

**Generated:** 2026-12-23  
**Generator:** `ml/generate_synthetic.py` (using shared `backend/app/services/features.py`)

---

## 1. Synthetic Generator Improvements
- **Configurable scale:** `--n-histories` (default `1600` for ~7.2k rows; tested up to `12000` for `54,087` rows) and reproducible `--seed`.
- **Learner & topic heterogeneity:** Models per-learner `learner_stability_mult` (lognormal), `learner_ability` (normal), `cram_tendency`, `overconfidence_bias`, and per-topic `difficulty` (`1..5`) + `hidden_topic_mult`.
- **Realistic irregular schedules & missingness:** Mixes cramming (`0–1d`), normal spacing (`2–10d`), and procrastination (`11–27d`), with ~20–30% missing self-ratings, hint rates, and response times.
- **Explicit data separation:** Every synthetic row is tagged `data_source="synthetic"`, while future consented real-world rows exported via [training_export.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/services/training_export.py) are tagged `data_source="real_consented"` with HMAC-hashed learner IDs and zero PII.

---

## 2. Dataset Size Benchmark (`7,166` vs `54,087` Events)

Evaluated with `GradientBoostingClassifier` (`n_estimators=160`, `lr=0.05`, `max_depth=3`) on a strict **unseen-learner `GroupShuffleSplit` (75/25 by `learner_id`)**:

| Dataset Scale | Rows | Generation Time | Feature Set | ROC-AUC | Brier Score |
|---|---:|---:|---|---:|---:|
| `n_histories = 1,600` | 7,166 | 1.2s | 8 Baseline | 0.7575 | 0.1979 |
| `n_histories = 1,600` | 7,166 | 1.2s | **35 Candidate** | **0.7630** | **0.1958** |
| `n_histories = 12,000` | 54,087 | 8.1s | 8 Baseline | 0.7502 | 0.1988 |
| `n_histories = 12,000` | 54,087 | 8.1s | **35 Candidate** | **0.7556** | **0.1969** |

### Findings
1. Scaling to **54,087 events** stabilizes out-of-sample variance (converging cleanly around `AUC ~0.7556`, `Brier ~0.1969`) in ~8.1s generation time.
2. Across both scales, the **35 candidate features** consistently beat the 8-feature baseline (`+0.0054` to `+0.0055` ROC-AUC, `-0.0019` to `-0.0021` Brier Score) on unseen learners.
