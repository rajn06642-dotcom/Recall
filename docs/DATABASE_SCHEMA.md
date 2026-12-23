# Database Schema & Migrations — Knowledge Plus

**Module:** `backend/app/repository.py` (SQLite default; optional MongoDB via `backend/app/mongo_store.py`)

## Schema Migrations (`schema_migrations`)
Migrations execute idempotently on connection initialization:
1. `v1_core_tables`: Legacy `/api/*` tables (`topics`, `study_logs`, `quiz_attempts`, `revision_plans`, `flagged_questions`).
2. `v2_kp_multi_student`: Multi-student tables (`students`, `kp_units`, `kp_attempts`, `kp_generated_quizzes`, `kp_plan_items`, `kp_learning_sessions`, `kp_recommendations`, `kp_feedback`).
3. `v3_learner_profiles_and_topic_states`: `learner_profiles` (`student_id` PK) and `topic_memory_states` (`(student_id, topic_id, level)` PK).
4. `v4_security_and_indexes`: Indexes `idx_kp_attempts_student_date`, `idx_kp_plan_student_comp`, `idx_kp_sessions_student`, `idx_kp_recs_student`.
5. `v5_model_monitoring_and_consent`:
   - `learner_consent` (`student_id` PK, `consent_granted`, `updated_at`, cascading delete)
   - `prediction_logs` (`id` PK, `learner_pseudonym` HMAC-SHA256, `topic_id`, `level`, `prediction_timestamp`, `scheduled_horizon_days`, `model_version`, `feature_snapshot_json`, `formula_prediction`, `ml_prediction`, `final_prediction`, `relevant_review_events_json`, `data_source`, `attempt_kind`, `actual_outcome`, `actual_score_pct`, `assessment_timestamp`)
   - Indexes: `idx_pred_logs_pseudo_topic`, `idx_pred_logs_source_status`.
