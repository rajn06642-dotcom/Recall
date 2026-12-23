# Security & Reliability Review — Knowledge Plus

**Date:** 2026-12-23  
**Scope:** Authentication, authorization, database access, API configuration, ML artifact loading, request validation, logging, and deployment hygiene.

---

## 1. Implemented Hardening & Reliability Controls

### 1.1 Password Storage & Authentication (`backend/app/services/auth.py`)
- **Password hashing:** PBKDF2-HMAC-SHA256 with 16-byte cryptographic random salt (`secrets.token_bytes(16)`), constant-time verification (`hmac.compare_digest`), and iteration count upgraded from `120,000` to `310,000` (`_PBKDF2_ROUNDS = 310_000`) while remaining backward-compatible with existing stored hashes (which embed their own iteration count).
- **JWT signing & expiration:** `HS256` tokens with explicit `iat` and `exp` claims (`JWT_EXPIRY_HOURS`, default 7 days / 168 hours).
- **No hardcoded fallback secret:** Replaced static fallback secret with an ephemeral per-process secret (`_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(48)`) when `JWT_SECRET` is unset, preventing predictable token forging in development.

### 1.2 Server-Side Authorization & User Isolation (`backend/app/api/kp_compat.py`, `backend/app/services/auth.py`)
- All student-scoped endpoints call `get_current_student` (returns `401` on missing/invalid/expired JWT) and `ensure_student_owner` (returns `403` when the authenticated `student_id` does not match the requested `student_id`).
- Protected routes include `/dashboard/{student_id}`, `/predictions/{student_id}/{topic_id}`, `/plan/{student_id}`, `/attempts/{attempt_id}`, `/attempts/student/{student_id}`, `/learning-sessions/{student_id}`, `/ai/recommendations/{student_id}`, `/profile/{student_id}`, `/profile/{student_id}/topics/{topic_id}`, and `aiquiz-*` quiz submissions.
- Quiz answer keys (`correct_answer`, `explanation`, `wrong_option_reasons`) are stripped from `GET /quiz/{topic_id}` responses and evaluated strictly server-side on `POST /quiz/submit`.

### 1.3 Rate Limiting & Brute-Force Protection (`backend/app/services/rate_limit.py`, `backend/app/api/kp_compat.py`)
- Added thread-safe `SlidingWindowLimiter`:
  - `LOGIN_LIMITER`: 10 requests per 300 seconds per client key on `POST /auth/login` (returns HTTP `429`).
  - `AI_LIMITER`: 40 requests per 60 seconds per student/client on `POST /llm/explain` and `POST /ai/analyze-syllabus` (returns HTTP `429`).

### 1.4 Sensitive Information Redaction (`backend/app/services/rate_limit.py`, `backend/app/main.py`)
- Added `redact_secrets()` and `RedactSecretsFilter` attached to the root Python logger so logs automatically scrub:
  - Google/Vertex API keys (`AQ.*`, `AIza*`)
  - MongoDB connection credentials (`mongodb+srv://user:pass@` -> `mongodb+srv://user:[REDACTED_PWD]@`)
  - `Bearer <token>` authorization headers (`Bearer [REDACTED_TOKEN]`).

### 1.5 Request Size Limits & CORS Hardening (`backend/app/main.py`)
- Added `enforce_request_size_limit` middleware (`MAX_REQUEST_BYTES = 1_048_576` / 1 MB), returning HTTP `413` when `Content-Length` exceeds 1 MB.
- Stripped wildcard `"*"` from `ALLOWED_ORIGINS` when `allow_credentials=True` is enabled on `CORSMiddleware`.

### 1.6 Trusted ML Artifact Loading (`backend/app/services/ml_service.py`)
- Added `RetentionMLService._is_trusted_artifact_path()` restricting `joblib.load()` to resolved paths inside `PROJECT_ROOT/ml/artifacts`, `BACKEND_ROOT/ml/artifacts`, or `tempfile.gettempdir()`.
- Any external or untrusted `.joblib` path is refused safely (`model_loaded = False`, `model_version = "untrusted (formula fallback)"`), falling back to the mathematical retention engine.

### 1.7 Database Indexes, Pagination & Migrations (`backend/app/repository.py`, `backend/app/api/kp_compat.py`)
- Added SQLite schema migration `v4_security_and_indexes` creating indexes:
  - `idx_kp_attempts_student_date` on `kp_attempts(student_id, completed_at)`
  - `idx_kp_plan_student_comp` on `kp_plan_items(student_id, completed)`
  - `idx_kp_sessions_student` on `kp_learning_sessions(student_id, created_at)`
  - `idx_kp_recs_student` on `kp_recommendations(student_id, created_at)`
- Added pagination parameters (`limit: int = Query(50, ge=1, le=200)`, `offset: int = Query(0, ge=0)`) and `total` count to `GET /attempts/student/{student_id}`.

---

## 2. `.env` Audit & Credential Rotation Guidance

An audit of local `.env` key names (performed without printing any secret values) confirmed the presence of:
`GEMINI_API_KEY`, `GEMINI_API_KEYS`, `GEMINI_MODEL`, `DATABASE_PATH`, `TARGET_RECALL_THRESHOLD`, `DEFAULT_INITIAL_STABILITY`, `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_RETRIES`.

**Credentials requiring manual rotation before/after public submission or deployment:**
1. **`GEMINI_API_KEY` and `GEMINI_API_KEYS`:** If an earlier `.env` file was ever included in a shared project archive or chat, rotate these keys in Google AI Studio / Google Cloud Console and keep `.env` excluded from git/archives (`.gitignore` and `.dockerignore` already exclude `.env`).
2. **`MONGODB_URI`:** If a MongoDB Atlas connection string with username/password was ever shared in screenshots or logs, rotate the database user's password in MongoDB Atlas.
3. **`JWT_SECRET`:** Set a strong, randomly generated `JWT_SECRET` environment variable in production (Render / Cloud Run) rather than relying on the ephemeral per-process dev secret.

---

## 3. Remaining Deployment Considerations

1. **Legacy `/api/*` endpoints (`backend/app/api/topics.py`, `risk.py`, `plan.py`, `quiz.py`, `progress.py`):**
   - These unauthenticated legacy routes remain active to preserve backward compatibility with the original dashboard API contract and existing `test_api.py` integration tests.
   - **Recommendation:** If deploying exclusively for the authenticated Knowledge Plus UI, disable or protect `/api/*` routes with `get_current_student` (or restrict them behind a feature flag).
2. **In-Memory Rate Limiting (`SlidingWindowLimiter`):**
   - The current limiter operates per-process, which is effective for single-instance Render/Docker deployments.
   - **Recommendation:** If scaling horizontally across multiple backend workers/replicas, move rate-limit counters to a shared store (e.g., Redis).
3. **Database Backups:**
   - Ensure MongoDB Atlas automated snapshots are enabled for production persistence, as container-local SQLite files reset on ephemeral container restarts.
