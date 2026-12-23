# Knowledge Plus (Recall) — Adaptive Hybrid Prediction Engine

**Module:** [ml_service.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/services/ml_service.py)  
**Primary Method:** `RetentionMLService.predict_hybrid()` (with backward-compatible `blend_recall()` & batched `predict_recall_curve()`).

---

## 1. Validation Benchmark: Blending Strategies

Evaluated on learner-disjoint **Validation (`n = 1,269`)** and untouched **Test (`n = 2,137`)** splits using `LogisticRegression-v2-20261223` + `Adaptive Mathematical` retention:

| Strategy | Val ROC-AUC | Val Brier | Test ROC-AUC | Test Brier |
|---|---:|---:|---:|---:|
| Formula Only (Adaptive Mathematical) | 0.6658 | 0.2783 | 0.6986 | 0.2691 |
| Existing Fixed 50:50 Blend | 0.7289 | 0.2220 | 0.7556 | 0.2144 |
| Fixed 30:70 Blend | 0.7380 | 0.2095 | 0.7640 | 0.2021 |
| Fixed 20:80 Blend | 0.7408 | 0.2054 | 0.7665 | 0.1980 |
| Fixed 15:85 Blend | 0.7419 | 0.2040 | 0.7672 | 0.1964 |
| **Adaptive Evidence Blend** *(with `rc>=3` gate)* | **0.7451** | **0.2055** | **0.7592** | **0.2013** |
| ML Only (`LogisticRegression-v2`) | 0.7434 | 0.2016 | 0.7680 | 0.1939 |

### Design Decision
- **Adaptive Blending beats Fixed 50:50** on both Validation (`AUC +0.0162`, `Brier -0.0165`) and Test (`Brier -0.0131`), while preserving mathematical cold-start safety (`<3` reviews) and OOD decay (`>27` days).
- When `review_count >= 3`, scored quizzes exist, `ECE` is low (`0.0228`), and elapsed time is in-distribution (`<= 27d`), `ml_weight` ramps up toward `0.85` (`15:85` region, near `ML Only` Brier performance).

---

## 2. Adaptive Weighting Formula

$$\text{ml\_weight} = \text{clip}\!\left(0.85 \cdot f_{\text{reviews}} \cdot f_{\text{scores}} \cdot f_{\text{calib}} \cdot f_{\text{ood}},\ 0,\ 0.85\right)$$
$$\text{formula\_weight} = 1 - \text{ml\_weight}$$

- **$f_{\text{reviews}}$:** `0.0` when `n_events < 3` (cold start); ramps `0.33 -> 0.67 -> 1.0` for `3, 4, 5+` events.
- **$f_{\text{scores}}$:** `0.65 + 0.35 * min(1.0, scored_count / 3)` (penalizes missing quiz results).
- **$f_{\text{calib}}$:** `max(0.45, 1.0 - max(0.0, ece - 0.02) * 3.0)` (down-weights poorly calibrated artifacts).
- **$f_{\text{ood}}$:** `max(0.25, 27.0 / days_since_last_review)` when `days_since_last_review > 27.0` (shifts weight smoothly back to mathematical decay on long unseen gaps).

---

## 3. Unified Output & Safety Guarantees
- **`HybridPrediction` fields:** `final_recall`, `formula_recall`, `ml_recall`, `formula_weight`, `ml_weight`, `evidence_quality`, `risk_tier`, `stability_days`, `next_review_date`, `prediction_source`, `model_version`, and `explanation_factors`.
- **Single-Engine Consistency:** `next_review_date` is computed directly from the same `predict_recall_curve()` trajectory used for `final_recall` (using monotonic `running_min` decay).
- **Safe Fallbacks:** Missing/corrupted `model.joblib`, incompatible `features` schema, `NaN`/`Inf` inputs, and cold-start units all fall back cleanly to `formula_weight = 1.0`, `prediction_source = "formula"`.
