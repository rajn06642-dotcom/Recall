# Mathematical Retention Model — Knowledge Plus

**Module:** `backend/app/services/retention.py`

## 1. Baseline & Candidate Decay Curves
- **Exponential (Ebbinghaus baseline):**
  $$R(t) = \exp\left(-\frac{t}{S}\right)$$
  where $t \ge 0$ is days elapsed since the last review and $S > 0$ is memory stability in days.
- **Power-Law candidate:**
  $$R_{\text{power}}(t) = \left(1 + \frac{t}{S}\right)^{-\beta}$$
  evaluated alongside the exponential model in `evaluate_decay_models()`.
- **Forgetting window:** Threshold crossing time $t^* = -S \ln(\theta)$ (for target recall $\theta$, default `0.70`), clamped against rounding drift.

## 2. Adaptive Memory State (`replay_adaptive_memory`)
Historical events are sorted chronologically and replayed deterministically without future leakage:
- Tracks `stability_days`, `retrievability`, `difficulty` (`1..5`), `review_count`, `success_count`, `failure_count`, `consecutive_successes`, `days_since_last_review`, `last_interval_days`, `last_quiz_score`, `self_rating`, and `forgetting_rate_est`.
- **Same-day cramming protection:** Same-day repeated reviews receive diminishing stability gains (`0.15x` scaling) so cramming cannot inflate long-term stability.
- **Failure decay:** Low quiz scores (`< 60%`) reduce stability proportionally instead of resetting recall to `100%`.
- **Spacing bonus:** Strong performance after meaningful spacing (`>= 2` days) receives larger stability multipliers, tempered by topic difficulty and repetition diminishing returns.
- **Monotonicity & Bounds:** `R(t)` is strictly clamped to `[0, 1]` and never increases with elapsed time without a new learning event.
