# Model Monitoring Architecture — Knowledge Plus

**Date:** 2026-12-23  
**Modules:** `backend/app/services/monitoring.py`, `backend/app/repository.py`, `backend/app/api/kp_compat.py`

---

## 1. Privacy-Conscious Pre-Assessment Event Logging

When an authenticated learner has explicitly granted monitoring consent (`GET/POST /privacy/consent`), Knowledge Plus logs predictions **before** assessment outcomes become available (`prediction_logs` table, migration `v5_model_monitoring_and_consent`):

| Field | Description |
| :--- | :--- |
| `learner_pseudonym` | 16-char HMAC-SHA256 pseudonym via `anonymize_student_id()` — never raw student ID, name, or email. |
| `topic_id`, `level` | Unit identifier (`topic_id` slug + `beginner`/`intermediate`/`hard`). |
| `prediction_timestamp` | UTC ISO-8601 timestamp recorded when the assessment is issued (`GET /quiz/{topic_id}`) or pre-submission. |
| `scheduled_horizon_days` | Elapsed days since the prior review event at prediction time. |
| `model_version` | Active ML model version (or fallback status) at prediction time. |
| `feature_snapshot` | JSON dict of features computed strictly from events **before** the target assessment. |
| `formula_prediction` | Mathematical recall probability `[0, 1]`. |
| `ml_prediction` | ML recall probability `[0, 1]`, or `null` when cold-start / fallback applies. |
| `final_prediction` | Hybrid blended recall probability `[0, 1]`. |
| `relevant_review_events` | Non-PII summary (`prior_event_count`, `prior_scored_count`, `prior_dates`, `estimated_stability_days`). |
| `data_source` | Strictly labeled `"real_consented"` (vs `"synthetic"`). |
| `attempt_kind` | `"first_unassisted"` vs `"assisted_or_repeated"`. |
| `actual_outcome` | Binary target (`1` if `score_pct >= 60.0`, else `0`), `null` until `POST /quiz/submit`. |
| `actual_score_pct` | Observed quiz percentage `[0, 100]`, `null` until submission. |
| `assessment_timestamp` | UTC ISO-8601 timestamp recorded on `POST /quiz/submit` (`>= prediction_timestamp`). |

### Consent, Data Minimization & Deletion
- **Default opt-out:** No prediction logs are written unless `consent_granted` is `true` in `learner_consent`.
- **Zero PII in logs:** `prediction_logs` contains no `student_id` foreign key, email, name, or free-text notes.
- **Revocation & deletion:** `POST /privacy/consent` supports `delete_existing_logs: true` (or `purge_on_revoke: true`), and `DELETE /privacy/delete` purges all `prediction_logs` for the learner's HMAC pseudonym alongside account deletion.

---

## 2. Prediction Target Definition

- **Primary target (`first_unassisted`):** Unassisted recall (`hints_used_count == 0` and not a same-day repeated attempt on that unit) where `actual_score_pct >= 60.0`.
- **Secondary target (`assisted_or_repeated`):** Attempts where the learner used hints or retook the same unit on the same day. Monitoring reports can filter by `attempt_kind=first_unassisted` so assisted retries do not inflate apparent model accuracy.

---

## 3. Monitored Signals (`GET /monitoring/summary`)

`compute_monitoring_report()` reports:
1. **Prediction vs. Outcome:** Mean predicted recall, observed recall rate, accuracy, Log Loss, ROC-AUC.
2. **Calibration Monitoring:** Expected Calibration Error (ECE) and 5-bin reliability breakdown (`0.0-0.2` through `0.8-1.0`).
3. **Brier Score Monitoring:** Overall Brier score vs. mathematical formula Brier vs. ML-only Brier, with `brier_alert = true` if Brier exceeds `0.25`.
4. **Feature Distribution & Drift:** Live mean, std, min, max, and `z_shift_vs_train` compared against `feature_reference_stats` in `metrics.json` (`drift_alert = true` when `z_shift > 2.0`).
5. **Missing-Data & Fallback Rate:** Per-feature missing/NaN rate and `ml_fallback_rate` (fraction of predictions where `ml_prediction` was `null`).
6. **Performance by Learner-History Size:** Count, mean predicted recall, observed recall, and Brier score across `0-2 events (cold start)`, `3-5 events`, and `6+ events`.
7. **Model Version Tracking:** Per-version prediction count, resolved count, Brier score, and first/last seen timestamps.
8. **Real-World Data Sufficiency:** Explicitly flags `sufficient_for_promotion = false` until at least **50** resolved `first_unassisted` `real_consented` assessments (with at least **10** positive and **10** negative outcomes) are collected.
