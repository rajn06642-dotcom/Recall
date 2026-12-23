# Knowledge Plus (Recall) — Phase 2 Foundation Fixes Report

**Completed:** 2026-12-23  
**Verification:** `68 passed in 30.63s` (`pytest`), `✓ built in 4.90s` (`npm run build`).

---

## 1. Changes Implemented

### Secrets, Hygiene & Ignore Rules
- **Removed hardcoded JWT fallback secret ([auth.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/services/auth.py)):** Replaced `_DEV_FALLBACK_SECRET` literal with runtime-generated `_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)` and added clear warning/error logging when `JWT_SECRET` is unset.
- **Hardened ignore files ([.gitignore](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/.gitignore), [backend/.dockerignore](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/.dockerignore)):** Excluded `.env`, `.env.*` (keeping `!.env.example`), `frontend/.env*`, `data/`, `*.db`, `*.sqlite`, `*.sqlite3`, `*.log`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `node_modules/`, and `dist/`.

### Configuration, Startup & Shutdown
- **Configuration validation ([config.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/config.py)):** Added bounds validation in `load_settings()` for `TARGET_RECALL_THRESHOLD` (`(0, 1)`), `MIN_STABILITY_DAYS` / `MAX_STABILITY_DAYS`, and clamped `GEMINI_TIMEOUT_SECONDS` / `GEMINI_MAX_RETRIES`.
- **Single startup seed & clean Mongo shutdown ([main.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/main.py), [mongo_store.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/mongo_store.py)):** Removed the duplicate `_maybe_seed_demo_data()` invocation in `lifespan` (runs once in `create_app`) and added `mongo_store.close_mongo_clients()` on app shutdown.

### Single Authoritative ML Artifact Source
- **Authoritative `ml/artifacts/` + deterministic sync ([sync_artifacts.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/ml/sync_artifacts.py), [train.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/ml/train.py), [config.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/config.py)):**
  - `_resolve_ml_artifact` now resolves `ml/artifacts/` first in the monorepo and falls back to `backend/ml/artifacts/` inside container builds.
  - Added `sync_deployment_artifacts()` (invoked automatically at the end of `train_and_save()`) to copy `model.joblib` and `metrics.json` to `backend/ml/artifacts/` with SHA-256 verification.

### Database Migrations & Attempt Payload Integrity
- **Idempotent schema migrations ([repository.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/repository.py), [mongo_store.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/mongo_store.py)):** Added `schema_migrations` tracking (`v1_core_tables`, `v2_kp_multi_student`) without altering or deleting existing learner data.
- **Fixed `list_kp_attempts` omitting `payload`:** Both SQLite and MongoDB adapters now return parsed `payload` so `GET /attempts/student/{student_id}` populates `correct_answers`, `total_questions`, and `review`.

### Service Extraction & API Contract/Security Fixes
- **Extracted domain logic ([kp_logic.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/services/kp_logic.py), [kp_compat.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/api/kp_compat.py)):** Moved `FEATURE_LABELS`, `compute_streak_days`, `tier_to_kp_risk`, `compute_unit_state`, and `record_study_boost` out of `kp_compat.py` into `app/services/kp_logic.py` while preserving all existing API contracts and test aliases.
- **Fixed `POST /llm/explain` attempt lookup ([kp_compat.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/api/kp_compat.py)):** Unpacked `(owner_id, payload) = get_kp_attempt(...)`, enforced `ensure_student_owner(owner_id, student)`, and restored missed-question extraction.
- **Enforced generated quiz ownership & TTL ([kp_compat.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/app/api/kp_compat.py)):** `POST /quiz/submit` now rejects cross-student submissions (`403`) and expired `aiquiz-*` sessions (`410`).

### New Regression Tests
- Added [test_foundation_fixes.py](file:///c:/Users/nithi/Downloads/Knowledge%20Plus/knowledge-retention-predictor/backend/tests/test_foundation_fixes.py) (3 tests covering attempt history payloads, `/llm/explain` ownership, expired/cross-student quiz submission, config validation, and artifact sync).

---

## 2. Verification Results

| Check | Result | Notes |
|---|---|---|
| `pytest backend/tests -q` | **68 passed, 0 failed** (`30.63s`) | All 65 existing + 3 new regression tests |
| `cd frontend && npm run build` | **✓ built in 4.90s** | 61 production assets bundled |

---

## 3. Unresolved Issues (Queued for Next Phases)
1. **ML Split Learner Leakage (P0-1):** `ml/train.py` still needs unseen-learner grouped evaluation (`train_students` ∩ `test_students` = 0) alongside chronological evaluation.
2. **Same-Day Cramming Stability Compounding (P0-2):** `retention.py` `recompute_topic_stability` still needs gap-aware diminishing returns for `gap_days < 1`.
3. **30-Day ML Curve Non-Monotonicity & `day=0` Consistency (P0-4):** `ml_service.py` / `kp_compat.py` need monotonic trajectory post-processing (`cummin`) and batched inference.
4. **Frontend Confusion Matrix / High-Risk Recall Polarity (P1-1):** `ConfusionMatrix.jsx` and `EvaluationPage.jsx` still need label alignment with `0 = Forgot, 1 = Recalled`.
5. **Legacy `/api/*` Auth (P1-3) & Thin Fallback Banks (P2-2):** Legacy `/api/*` routes remain open for backward compatibility, and 4 newer topic banks have 1 fallback question per level.
