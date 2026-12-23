# Knowledge Plus (Recall) — Prioritized Upgrade Plan

This plan sequences fixes safely from **P0 (Critical)** to **P3 (Optional)** while preserving all existing API contracts, dual SQLite/MongoDB persistence, and offline-first Gemini fallbacks.

---

## Implementation Order

### Stage 1 — Scientific Validity & Data Integrity (P0)
1. **Fix `recompute_topic_stability` gap awareness (`backend/app/services/retention.py`):**
   - Pass `gap_days = (event_date - prev_date).days` in `recompute_topic_stability`.
   - Penalize same-day cramming (`gap_days == 0`: minimal/capped stability boost, e.g. `1.05x` instead of compounding `2.2x` repeatedly) and apply gentle lapse decay when `gap_days > 2 * stability`.
   - Add tests in `backend/tests/test_retention.py` verifying same-day cramming does not explode `S` while spaced reviews grow `S` as expected.
2. **Fix Attempt History & AI Mistake Explainer payload bugs (`backend/app/repository.py`, `backend/app/mongo_store.py`, `backend/app/api/kp_compat.py`):**
   - Include `payload` in `list_kp_attempts` (or add `include_payload=True` option) so `GET /attempts/student/{student_id}` populates `correct_answers`, `total_questions`, and `review`.
   - Fix `llm_explain` to unpack `(owner_id, payload) = get_kp_attempt(...)`, enforce `ensure_student_owner(owner_id, student)`, and extract missed questions accurately.
   - Add regression tests in `backend/tests/test_review_fixes.py`.
3. **Fix Monotonic 30-Day ML Projection & `day=0` Consistency (`backend/app/services/ml_service.py`, `backend/app/api/kp_compat.py`):**
   - Add `predict_recall_curve(...)` / `predict_recall_batch(...)` with monotonic non-increasing enforcement (`np.minimum.accumulate`) across `day = 0..30` so future retention never rises without a review.
   - Align `_compute_unit_state` and `get_prediction` at `day = 0` (`days_elapsed` without `max(1.0, ...)` mismatch).
   - Add unit tests verifying monotonicity over `day = 0..30`.
4. **Fix ML Evaluation Split & Group Leakage Audit (`ml/train.py`, `ml/evaluate.py`):**
   - Add an **unseen-learner holdout split** (`GroupShuffleSplit` by `learner_id`) alongside the chronological split so `metrics.json` reports both temporal and unseen-learner generalization (`train_students` ∩ `test_students` = 0).
   - Re-sync `ml/artifacts/*` and `backend/ml/artifacts/*` after retraining.

### Stage 2 — Correctness, Security & Migrations (P1)
5. **Fix Confusion Matrix & High-Risk Recall Polarity (`frontend/src/components/charts/ConfusionMatrix.jsx`, `frontend/src/pages/EvaluationPage.jsx`, `ml/train.py`):**
   - Correct matrix labels to match `[0 = Forgot, 1 = Recalled]` (`True Forgot (TN/Flagged)`, `Missed Forgot (FN)`, `False Alarm (FP)`, `True Recalled`).
   - Display Forgot-class recall & precision explicitly under "High-Risk Recall".
6. **Enforce Generated Quiz TTL & Student Ownership on Submit (`backend/app/api/kp_compat.py`):**
   - Validate `expires_at` and `stored["student_id"] == student["id"]` in `POST /quiz/submit`.
   - Add tests for expired and cross-student quiz submission rejection.
7. **Add Lightweight Idempotent Schema Migrations (`backend/app/migrations.py`, `repository.py`, `mongo_store.py`):**
   - Track applied schema/index versions in `schema_migrations` for both SQLite and MongoDB.
8. **Secure Legacy `/api/*` Mutating Routes (`backend/app/api/topics.py`, `plan.py`, `quiz.py`):**
   - Protect mutating `/api/*` routes (or gate behind an environment toggle / JWT) and update `test_api.py`.

### Stage 3 — Completeness & Polish (P2)
9. **Sync Target Threshold Label (`kp_compat.py` + `RetentionPage.jsx`):**
   - Expose `target_threshold_pct` from `/predictions/{student_id}/{topic_id}` so the explanatory formula card matches the backend threshold (`70%`).
10. **Expand Fallback Bank Questions (`backend/content/*.json`):**
    - Add 6–8 verified questions per level for the 4 newer topics (`prompt-engineering`, `data-structures-algorithms`, `fastapi-backend`, `deep-learning-nlp`).
11. **Gate Demo Controls in Production (`frontend/src/services/api.js`, `App.jsx`):**
    - Ensure production builds never invoke unimplemented `/demo/*` routes.

### Stage 4 — Optional Enhancements (P3)
12. **Calibrated Classifier / Sequence Baseline Comparison (`ml/train.py`, `ml/evaluate.py`):**
    - Benchmark `CalibratedClassifierCV` / `MLPClassifier` on the unseen-learner split.

---

## Verification Checklist (Per Stage)
- Run `.venv/Scripts/python.exe -m pytest backend/tests -v` after each backend/ML change.
- Run `cd frontend && npm run build` after each frontend change.
- Re-verify `ml/artifacts/` == `backend/ml/artifacts/` parity before any deployment.
