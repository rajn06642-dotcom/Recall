# Knowledge Plus (Recall) — Adaptive Retention Engine Specification

**Engine Version:** `adaptive-v2.0` (`backend/app/services/retention.py`)  
**Status:** Implemented & verified (`pytest` suite).

---

## 1. Tracked Learner-Topic Variables (`AdaptiveMemoryState`)

Every `(student, topic, level)` unit replays chronological events up to `as_of` (`ev_date <= as_of`, ignoring future-dated events) into a deterministic `AdaptiveMemoryState` tracking all 12 variables:

1. `stability_days` ($S > 0$, clamped to `[min_stability_days, max_stability_days]`)
2. `retrievability` ($R \in [0, 1]$, anchored at Day 0 so failed/0% quizzes never read 100%)
3. `topic_difficulty` ($D \in \{1..5\}$)
4. `review_count` (total valid events up to `as_of`)
5. `successful_retrievals` (quiz $\ge 60\%$, self-rating $\ge 2$, or plain revision)
6. `failed_retrievals` (quiz $< 60\%$ or self-rating $= 1$)
7. `consecutive_successes` (resets to $0$ on failure)
8. `days_since_last_review` ($t = \max(0, (\text{as\_of} - t_{\text{last}}).\text{days})$)
9. `last_spacing_days` & `mean_spacing_days` (actual inter-review intervals)
10. `last_quiz_score_pct` (`float | None` — `None` strictly distinguished from `0.0`)
11. `last_self_rating` (`int | None`)
12. `historical_forgetting_rate` ($\text{failed\_retrievals} / \text{review\_count}$)

---

## 2. Mathematical Models

### A. Baseline Exponential Model (Ebbinghaus)
$$R_{\text{exp}}(t, S) = \exp\!\left(-\frac{t}{S}\right), \qquad t^* = -S \ln(\theta)$$
- Default calibrated model (`model_type="exponential"`).

### B. Candidate Power-Law Model (FSRS-Inspired Custom Heuristic)
$$R_{\text{pow}}(t, S) = \left(1 + F \cdot \frac{t}{S}\right)^{-w}, \qquad t^* = \frac{S}{F}\left(\theta^{-1/w} - 1\right)$$
with $w = 0.5$ and $F = 0.9^{-1/w} - 1 = \frac{19}{81} \approx 0.234568$, so $R_{\text{pow}}(S, S) = 0.90$.

> **Important Distinction:** While the power-law form and state variables are **FSRS-inspired**, the stability multipliers, cramming dampeners, and difficulty scaling are **custom MVP heuristics** — they are *not* fitted FSRS-4.5/FSRS-5 weights.

---

## 3. Corrected Behavioral Edge Cases

- **Same-day repeated reviews (`gap_days < 1`):** Passing repeats are damped to `same_day_max_multiplier = 1.05` (with `rep_bonus = 1.0`), preventing 5 same-day quizzes from compounding $S$ to 180 days.
- **Long study gaps (`gap_days > 2S`):** Applies a bounded lapse decay (`0.60x..1.00x`) before updating stability.
- **Meaningful spacing (`gap_days >= 2`):** Successful retrievals earn a logarithmic spacing bonus $\propto \ln(1 + \text{gap}) / \ln(15)$ plus a bounded streak factor.
- **Zero-score & failed quizzes (`score < 60%`):** Reduce stability (`0.70x..1.30x`) and anchor immediate recall (`0.10` at `0%` up to `0.64` below `60%`), never resetting recall to `100%`.
- **Missing vs zero quiz scores:** `None` is never coerced to `0.0`.
- **Event-based curve reconstruction (`build_forgetting_curve`):** Replays actual historical events up to `last_revision_date`, tagging each point as `observed_quiz`, `estimated_historical`, or `predicted_future`.

---

## 4. Validation Comparison (`ml/artifacts/synthetic_dataset.csv`, chronological test `n = 1,792`)

| Model | ROC-AUC | Brier Score | Notes |
|---|---:|---:|---|
| **Exponential Baseline** | **0.6777** | **0.2731** | Default calibrated heuristic |
| **Power-Law Candidate** | **0.6800** | **0.4194** | Slightly higher ranking AUC (+0.0023), uncalibrated Brier on $R(S,S)=0.90$ without re-fitting $S$ |

Because the exponential model is better calibrated without re-fitting $S$ on real longitudinal logs, `exponential` remains the default while `power_law` is available via `RetentionParams(model_type="power_law")`.

---

## 5. Limitations
- Heuristic coefficients are not fitted on real longitudinal learner logs.
- Blended ML adjustments require $\ge 3$ events and trained `model.joblib`.
