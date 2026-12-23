# Knowledge Plus (Recall) — Shared Feature Dictionary

**Authoritative Module:** [features.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/services/features.py)  
Used identically by `ml/generate_synthetic.py`, `backend/app/services/ml_service.py`, and `backend/app/services/training_export.py`.

---

## 1. Preserved Baseline Features (`BASELINE_FEATURES`, 8)

| # | Name | Type | Definition / Missing Handling |
|---|---|---|---|
| 1 | `days_since_last_review` | `float` | Days elapsed since most recent prior event (`>= 0.0`). |
| 2 | `review_count` | `float` | Count of prior events strictly before target assessment. |
| 3 | `mean_interval_days` | `float` | Mean gap between prior events (fallback `max(1.0, days_since_last_review)`). |
| 4 | `last_quiz_score` | `float` | Most recent prior quiz score normalized `[0, 1]` (fallback `0.70` when `has_quiz_history=0`). |
| 5 | `quiz_score_trend` | `float` | `last_quiz_score - prev_quiz_score` (`0.0` if `< 2` prior quizzes). |
| 6 | `difficulty` | `float` | Topic/level difficulty (`1.0..5.0`). |
| 7 | `self_rating_minus_score` | `float` | `(last_self_rating / 4.0) - last_quiz_score` (`0.0` if `has_self_rating=0`). |
| 8 | `cramming_flag` | `float` | `1.0` if any prior inter-review gap `<= 1.0` day, else `0.0`. |

---

## 2. Candidate Features (`CANDIDATE_FEATURES`, +27)

### Temporal
- `prev_interval_days`, `median_interval_days`, `std_interval_days` (`0.0` if `< 2` intervals)
- `spacing_ratio`: `days_since_last_review / max(1.0, mean_interval_days)`
- `reviews_last_7d`, `reviews_last_30d`: prior event counts within 7 and 30 days of `as_of`

### Performance
- `mean_quiz_score`, `rolling_quiz_avg_3`, `quiz_score_std`, `first_attempt_accuracy`
- `consecutive_successes`, `failed_attempts` (from `replay_adaptive_memory` on prior events)
- `has_quiz_history`: `1.0` if `>= 1` prior quiz exists (including `0.0%` scores), else `0.0`

### Memory
- `prev_stability_days`: pre-event stability $S$ from `replay_adaptive_memory`
- `pre_event_predicted_recall`: $\exp(-t / S_{\text{prev}})$
- `historical_forgetting_rate`: `failed_retrievals / review_count`
- `retrieval_success_rate`: `successful_retrievals / review_count` (`0.5` if 0 prior reviews)

### Behavioral (Zero Fabrication)
- `recent_cramming_intensity`: fraction of last 3 intervals `<= 1` day
- `study_consistency`: `1.0 / (1.0 + std_interval_days)`
- `has_self_rating`: `1.0` if any prior self-rating exists, else `0.0`
- `hint_usage_rate` + `has_hint_data`: observed prior hint fraction (`0.0` if `has_hint_data=0.0`)
- `mean_response_time_s` + `has_response_time`: observed prior response time (`0.0` if `has_response_time=0.0`)

### Difficulty
- `historical_question_difficulty` + `has_question_difficulty`: observed mean question difficulty (`difficulty` fallback if unavailable)
- `learner_topic_performance`: `mean_quiz_score - max(0.25, 0.85 - 0.10 * difficulty)`
