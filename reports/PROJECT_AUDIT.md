# Knowledge Plus (Recall) — Phase 1 Project Audit

**Audit Date:** 2026-12-23  
**Scope:** Full-stack, ML pipeline, retention science, persistence, GenAI integration, security, and deployment (Analysis only — zero source code modified in this phase).

---

## 1. Architecture Summary

The repository implements **Knowledge Plus (Recall)** across four layers:
- **Frontend (`frontend/`):** React 19 + Vite + Tailwind CSS v4 + Recharts + Framer Motion (`src/pages/`, `src/components/`, `src/services/api.js`, `src/services/http.js`).
- **Backend API (`backend/`):** FastAPI (`app/main.py`) serving both legacy `/api/*` endpoints (`topics.py`, `risk.py`, `plan.py`, `quiz.py`, `progress.py`, `health.py`) and KnowledgePulse student-scoped endpoints (`app/api/kp_compat.py`).
- **Intelligence Layer:**
  - Heuristic Ebbinghaus retention & stability (`backend/app/services/retention.py`).
  - ML blend service (`backend/app/services/ml_service.py`) loading `GradientBoostingClassifier` (`model.joblib`).
  - Gemini GenAI client (`backend/app/genai/gemini_client.py`) with `AQ.` Vertex/standard auto-fallback, backup key rotation, structured Pydantic outputs, blind quiz verification (`app/genai/quiz.py`), and rule-based planner fallback (`app/genai/planner.py`).
- **Persistence & Deployment:** Repository boundary (`backend/app/repository.py`) dispatching between SQLite (`data/retention.db`) and MongoDB Atlas (`backend/app/mongo_store.py`), containerized via `backend/Dockerfile`, `frontend/Dockerfile`, and `docker-compose.yml` (deployed on Render + Vercel).

---

## 2. Prioritized Findings

### P0 — Critical

#### P0-1: Learner & Trajectory Group Leakage in ML Time-Based Split
- **Location:** `ml/train.py` (`load_time_split`, lines 114–120), `ml/generate_synthetic.py` (lines 53–74), `ml/artifacts/metrics.json`
- **Evidence:** `metrics.json` reports `train_students: 200` and `test_students: 195` out of 200 total simulated learners (`7,165` rows across `1,600` histories). Because each trajectory starts randomly over days `0..119` and runs `3..6` checkpoints, early checkpoints of a `(learner_id, topic_id)` pair fall in `train` (`<= 2026-09-23`) while later checkpoints of the exact same learner and topic fall in `test` (`>= 2026-09-23`).
- **Impact:** Test metrics (`ROC-AUC 0.7538`, `Brier 0.2018`) measure within-trajectory interpolation rather than generalization to unseen learners/topics.
- **Recommended Solution:** Add a **grouped chronological / unseen-learner evaluation** (`GroupShuffleSplit` / `StratifiedGroupKFold` grouped by `learner_id`, plus a strict unseen-learner temporal holdout) alongside the existing chronological split, and report both honestly in `metrics.json`.

#### P0-2: Same-Day Cramming Compounding Inflates Stability Without Spacing
- **Location:** `backend/app/services/retention.py` (`recompute_topic_stability`, lines 204–243)
- **Evidence:** `recompute_topic_stability` iterates over `ordered[1:]` and calls `update_stability(...)` on every event without checking `gap_days = (event_date - prev_date).days`. Taking 4–5 quizzes or logging multiple study sessions on the same day (`gap_days == 0`) compounds `S` by `1.65x–2.20x` per event, driving `S` toward `180.0` days immediately. In contrast, `ml/generate_synthetic.py` (line 145) explicitly penalizes cramming (`0.72 if gap <= 1.0 else 1.0`).
- **Impact:** Overestimates long-term memory stability and underestimates forgetting risk for learners who cram multiple sessions in one day.
- **Recommended Solution:** Incorporate `gap_days` in `recompute_topic_stability` (diminishing/penalized stability growth when `gap_days < 1`, plus gentle decay if `gap_days > 2 * stability`), while keeping `update_stability` backward-compatible for existing unit tests.

#### P0-3: Attempt History & AI Mistake Explainer Receive Empty `payload`
- **Location:** `backend/app/repository.py` (`list_kp_attempts`, lines 739–746), `backend/app/mongo_store.py` (lines 400–409), `backend/app/api/kp_compat.py` (`list_student_attempt_history` lines 671–688, `llm_explain` lines 1149–1156)
- **Evidence:**
  1. `list_kp_attempts` selects `id, topic_id, level, accuracy, correct_answers, total_questions, created_at` and **omits** `payload_json` (SQLite) / `payload` (MongoDB). Consequently, `GET /attempts/student/{student_id}` always sees `row.get("payload") == None`, returning `correct_answers: 0`, `total_questions: 0`, and `review: []` on the Quiz History page.
  2. In `llm_explain`, `get_kp_attempt(db_path, str(attempt_id))` returns a tuple `(owner_id, payload)`, not a `dict`, so `isinstance(target_attempt, dict)` on line 1155 evaluates to `False`, leaving `mistake_lines` empty whenever `attemptId` is passed.
- **Impact:** Quiz History cannot show question-by-question review or counts, and "Explain mistakes" from the Results page loses the student's actual missed questions.
- **Recommended Solution:** Return `payload` (or a dedicated `list_kp_attempts_with_payload` / include `payload` cleanly) and unpack `(owner_id, payload)` with ownership verification (`ensure_student_owner`) inside `llm_explain`.

#### P0-4: Non-Monotonic 30-Day ML Curve & `day=0` Feature Inconsistency
- **Location:** `backend/app/services/ml_service.py` (`build_feature_row` lines 49–90, `blend_recall` lines 174–190), `backend/app/api/kp_compat.py` (`_compute_unit_state` line 175, `get_prediction` lines 770–777)
- **Evidence:**
  - `get_prediction` evaluates `GradientBoostingClassifier.predict_proba` at `day = 0..30` independently. Because tree splits on `days_since_last_review` are unconstrained, predicted retention can jump upward on later days (e.g., Day 27 > Day 26) without any review.
  - `_compute_unit_state` passes `days_since_last_review=max(1.0, days_elapsed)` at `Today`, whereas `get_prediction` passes `float(day)` starting at `0.0`, causing `Today` point estimates and `D0` curve points to diverge.
- **Impact:** Visually confusing upward spikes in the 30-day forgetting curve and subtle discrepancy between gauge and D0 curve.
- **Recommended Solution:** Apply monotonic non-increasing post-processing (`cummin` over `day = 0..30`) to the ML trajectory (or isotonic calibration) and align `days_since_last_review` between `_compute_unit_state` and `get_prediction`, plus batch the 31-row `predict_proba` call into a single DataFrame inference.

---

### P1 — High

#### P1-1: Confusion Matrix & "High-Risk Recall" Class Polarity Inverted in Frontend
- **Location:** `ml/train.py` (line 75), `frontend/src/components/charts/ConfusionMatrix.jsx` (lines 3–8), `frontend/src/pages/EvaluationPage.jsx` (line 71)
- **Evidence:** `train.py` computes `confusion_matrix(y_true, preds, labels=[0, 1])` on `y_true = recalled_correctly` (`0 = Forgot`, `1 = Recalled`). Thus `cm[0][0] = 605` is **True Forgot** and `cm[1][1] = 620` is **True Recalled**. However, `ConfusionMatrix.jsx` labels `matrix[0][0]` as `True Recalled (TN)` and `matrix[1][1]` as `True Forgot (TP)`. Similarly, `EvaluationPage.jsx` renders `model.recall` (`0.6851`, recall of class `1 = Recalled`) under the card titled **"High-Risk Recall"**.
- **Impact:** Misrepresents model evaluation metrics to users and reviewers.
- **Recommended Solution:** Align `ConfusionMatrix.jsx` labels to match `[0 = Forgot, 1 = Recalled]` (or export explicit `forgot_class_recall` / `forgot_class_precision` in `metrics.json`) and display the true Forgot-class recall (`605 / (605 + 282) = 68.2%`) under High-Risk Recall.

#### P1-2: Generated Quiz Ownership & Expiration Not Enforced on Submit
- **Location:** `backend/app/api/kp_compat.py` (`submit_kp_quiz`, lines 494–499)
- **Evidence:** `get_generated_quiz(db_path, str(quiz_id))` retrieves `student_id` and `expires_at`, but `submit_kp_quiz` never verifies `expires_at > now` or that `stored["student_id"]` matches the submitting `student["id"]`.
- **Impact:** Expired quizzes or another student's `quiz_id` could be submitted.
- **Recommended Solution:** Enforce TTL check (`datetime.fromisoformat(stored["expires_at"]) < now -> 410/404`) and ownership check (`if stored["student_id"] and stored["student_id"] != student["id"]: 403`).

#### P1-3: Legacy `/api/*` Mutating Endpoints Lack Authentication
- **Location:** `backend/app/api/topics.py`, `risk.py`, `plan.py`, `quiz.py`, `progress.py`
- **Evidence:** Legacy routes (`/api/topics`, `/api/topics/{id}/study`, `/api/plan/generate`, `/api/quiz/flag`) allow unauthenticated writes.
- **Impact:** Any anonymous caller can create topics or mutate legacy tables on the public Render URL.
- **Recommended Solution:** Keep `GET /api/health` public; either require JWT auth or an admin/service guard on mutating `/api/*` routes (updating `test_api.py` accordingly).

#### P1-4: No Versioned Database Migration Mechanism
- **Location:** `backend/app/repository.py` (lines 49–165), `backend/app/mongo_store.py` (lines 38–61)
- **Evidence:** Table creation (`CREATE TABLE IF NOT EXISTS`) and MongoDB index creation run ad-hoc on connection without a `schema_migrations` version table/collection.
- **Impact:** Adding columns or altering constraints in existing SQLite/MongoDB databases cannot be tracked or rolled back cleanly.
- **Recommended Solution:** Add a lightweight idempotent migration runner (`schema_version` / `migrations` table & collection) executed once at app startup.

---

### P2 — Medium

#### P2-1: Target Recall Threshold Copy Mismatch (70% Backend vs 80% UI Copy)
- **Location:** `backend/app/services/retention.py` (`target_threshold = 0.70`), `frontend/src/pages/RetentionPage.jsx`
- **Evidence:** Backend `compute_forgetting_window` uses `0.70` (`70%`), while `RetentionPage.jsx` explanatory text displays `80%` and `ln(0.80)`.
- **Recommended Solution:** Return `target_threshold_pct` from `GET /predictions/{student_id}/{topic_id}` and render it dynamically in `RetentionPage.jsx`.

#### P2-2: Thin Fallback Quiz Bank on 4 Newer Topics
- **Location:** `backend/content/{prompt-engineering,data-structures-algorithms,fastapi-backend,deep-learning-nlp}.{beginner,intermediate,hard}.json`
- **Evidence:** These 4 topics have only 1 fallback question per level if Gemini is unreachable (vs 8–10 on the original 4 topics).
- **Recommended Solution:** Expand each level of those 4 topics to at least 6–8 verified bank questions so offline fallback quizzes have full length.

#### P2-3: Remaining `MOCK_FALLBACK` Entries for Demo Controls
- **Location:** `frontend/src/services/api.js` (lines 45–49)
- **Evidence:** `advanceDemoDays`, `getDemoStatus`, and `seedDemoStudent` are still listed in `MOCK_FALLBACK` and have no backend endpoints, causing 404s if `DemoControlsPage` is visited in production (`VITE_USE_MOCKS=false`).
- **Recommended Solution:** Disable/hide Demo Controls cleanly in production builds (`import.meta.env.PROD`) or implement lightweight guarded dev-only endpoints.

#### P2-4: Uncommitted Indigo Theme Preview Changes
- **Location:** `frontend/src/components/ui/Button.jsx`, `frontend/src/index.css`
- **Evidence:** Local working tree contains unpushed clean-indigo theme edits made for localhost preview.
- **Recommended Solution:** Confirm user approval on the indigo theme, then either commit/push or revert cleanly before implementing Phase 2 upgrades.

---

### P3 — Optional

#### P3-1: Model Calibration & Sequence/Neural Comparison
- **Location:** `ml/train.py`, `ml/evaluate.py`
- **Evidence:** `GradientBoostingClassifier` (`ROC-AUC 0.7538`, `Brier 0.2018`, `ECE 0.0193`) outperforms the Ebbinghaus baseline (`ROC-AUC 0.6777`, `Brier 0.2731`) and Logistic Regression (`ROC-AUC 0.7481`, `Brier 0.2048`), but could be benchmarked against calibrated/regularized models or a lightweight MLP/sequence baseline on unseen-learner splits.

#### P3-2: Inference Batching for 30-Day Curve
- **Location:** `backend/app/api/kp_compat.py` (`get_prediction`, lines 769–783)
- **Evidence:** Calls `ml_service.blend_recall` 31 times in a loop (31 single-row DataFrame allocations + `predict_proba` calls per request).
- **Recommended Solution:** Add `predict_recall_batch(...)` in `ml_service.py` to score all 31 days in one `predict_proba` call.
