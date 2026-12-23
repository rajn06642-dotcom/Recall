# Knowledge Plus (Recall) — Data Leakage & Parity Audit

**Generated:** 2026-12-23  
**Verified By:** [test_feature_parity.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/tests/test_feature_parity.py) (`pytest`: `79 passed in 19.03s`)

---

## 1. Anti-Leakage Guarantees

1. **Strict Pre-Event Feature Window:**
   - In `ml/generate_synthetic.py` and `backend/app/services/training_export.py`, features for target checkpoint $k$ are extracted from `prior_events` ($0..k-1$) **before** the target quiz outcome `recalled_correctly` is sampled or revealed.
   - `observed_score`, `obs_rating`, `hint_rates`, and `response_times_s` for checkpoint $k$ are appended to `prior_events` **only after** checkpoint $k$'s feature row and target label are finalized.
2. **No Target Score Leakage:**
   - Verified in `test_no_target_leakage_and_missing_vs_zero_indicators` and `test_privacy_conscious_consented_export_strips_pii`: a target `85%` quiz outcome never modifies `last_quiz_score` (`0.70`) for that same assessment.
3. **Training-Serving Parity:**
   - `ml_service.build_feature_row` and `ml_service.build_candidate_feature_row` delegate directly to `app.services.features.extract_baseline_features` and `extract_features_before_event` — the exact functions called by `ml/generate_synthetic.py` and `training_export.py`.
4. **No Fabricated Behavioral Signals:**
   - Unavailable live signals (`hint_rates=None`, `response_times_s=None`, `question_difficulties=None`) emit `0.0` paired with explicit missing-value indicators (`has_hint_data=0.0`, `has_response_time=0.0`, `has_question_difficulty=0.0`).
5. **Real vs Synthetic Separation & Privacy:**
   - Synthetic rows carry `data_source="synthetic"`; consented real-world rows exported via `export_consented_student_rows(..., consent_granted=True)` carry `data_source="real_consented"`, strip all PII, and hash `student_id` via HMAC-SHA256.
