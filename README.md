# Knowledge Plus (Recall) — AI-Based Knowledge Retention Predictor & Adaptive Learning System

Knowledge Plus combines an adaptive mathematical forgetting-curve engine, a calibrated machine learning retention predictor, an adaptive spaced-repetition scheduler, and Gemini-powered quiz/study assistance inside a React + FastAPI application.

```mermaid
flowchart LR
    UI["React + Vite Frontend\n(frontend/)"] -->|REST + JWT| API["FastAPI Backend\n(backend/app/)"]
    API --> AUTH["Auth & Rate Limiters\n(PBKDF2 + JWT)"]
    API --> RET["Adaptive Retention Engine\n(retention.py)"]
    API --> ML["Hybrid ML Service\n(ml_service.py)"]
    API --> SCHED["Adaptive Scheduler\n(scheduler.py)"]
    API --> GENAI["Gemini Client + Verifier\n(fallback to local bank)"]
    API --> REPO["Repository Layer\n(repository.py)"]
    REPO --> DB[("SQLite / MongoDB Atlas")]
    ML --> ART["Validated ML Artifacts\n(ml/artifacts/)"]
```

---

## 1. Required Software Versions

- **Python:** `3.12+` (tested on `3.12-slim` in Docker and `3.14.3` on Windows)
- **Node.js:** `20+` LTS and **npm** `10+`
- **Docker (optional):** Docker Desktop / Compose v2+

---

## 2. Quick Start on Windows

### One-Click Launcher
Double-click `start_all.bat` in the project root, or run from PowerShell:
```powershell
.\start_backend.ps1   # Terminal 1 -> http://127.0.0.1:8000
.\start_frontend.ps1  # Terminal 2 -> http://localhost:5173
```

---

## 3. Manual Setup (Clean Environment)

### Python Environment Setup
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
Copy-Item .env.example .env
```

### Frontend Installation
```powershell
cd frontend
npm ci
Copy-Item .env.example .env
cd ..
```

### Database Configuration & Migrations
- **SQLite (Default):** Controlled by `DATABASE_PATH` (default `data/retention.db`). On startup, `repository._connect()` automatically creates all tables and applies idempotent schema migrations recorded in `schema_migrations`:
  - `v1_core_tables` (legacy `/api/*` topics, study logs, attempts, plans, flagged questions)
  - `v2_kp_multi_student` (`students`, `kp_units`, `kp_attempts`, `kp_generated_quizzes`, `kp_plan_items`, `kp_learning_sessions`, `kp_recommendations`, `kp_feedback`)
  - `v3_learner_profiles_and_topic_states` (`learner_profiles`, `topic_memory_states`)
  - `v4_security_and_indexes` (student/date/completion query indexes)
  - `v5_model_monitoring_and_consent` (`learner_consent`, `prediction_logs`)
- **MongoDB Atlas (Optional):** Set `MONGODB_URI` and `MONGODB_DB_NAME` in `.env` to persist student/unit/attempt data across ephemeral container restarts.

### Gemini API Configuration
Set **either** `GEMINI_API_KEY` (and optional comma-separated `GEMINI_API_KEYS` backup keys; keys starting with `AQ.` automatically route via `vertexai=True`) **or** `GOOGLE_CLOUD_PROJECT` + `GOOGLE_CLOUD_LOCATION` in `.env`.
If no key is configured or Gemini is unreachable, quiz generation and study planning automatically fall back to the local verified question bank and mathematical scheduler.

---

## 4. ML Pipeline (Dataset, Training, Evaluation, Retraining)

```powershell
# 1. Generate synthetic learner-topic dataset (ml/artifacts/synthetic_retention.csv)
.venv\Scripts\python.exe -m ml.generate_synthetic

# 2. Train, calibrate, and sync best model to backend/ml/artifacts/
.venv\Scripts\python.exe -m ml.train

# 3. Evaluate 9 baselines/models and generate ml/artifacts/calibration_plot.png
.venv\Scripts\python.exe -m ml.evaluate

# 4. Offline candidate retraining, comparison, promotion & rollback
.venv\Scripts\python.exe ml\retrain.py status
.venv\Scripts\python.exe ml\retrain.py retrain --synthetic-events 12000
.venv\Scripts\python.exe ml\retrain.py compare --version <candidate_version>
.venv\Scripts\python.exe ml\retrain.py promote --version <candidate_version>
.venv\Scripts\python.exe ml\retrain.py rollback
```

---

## 5. Starting Backend & Frontend Manually

```powershell
# Backend (from backend/)
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload

# Frontend (from frontend/)
cd frontend
npm run dev -- --port 5173
```

---

## 6. Docker Deployment

```powershell
Copy-Item .env.example .env
docker compose up --build
```
- Backend: `http://localhost:8000` (`GET /api/health`)
- Frontend: `http://localhost:5173`

---

## 7. Running Tests

```powershell
# Full backend, ML, security, contract & monitoring suite (isolated temp DBs)
.venv\Scripts\python.exe -m pytest backend\tests -q

# Frontend production build check
cd frontend
npm run build
```

---

## 8. Troubleshooting

- **`vite` not recognized / `EPERM` on `npm ci` (Windows):** Stop any running Vite dev server holding a lock on `lightningcss`, then run `npm ci`.
- **ML model shows `"none (formula fallback)"`:** Run `python -m ml.train` (or `python ml/sync_artifacts.py`) so `backend/ml/artifacts/model.joblib` exists.
- **CORS blocked in browser:** Ensure your frontend origin (e.g. `http://localhost:5173` or `https://your-app.vercel.app`) is listed in `ALLOWED_ORIGINS` (wildcard `*` is stripped when credentials are enabled).
- **Gemini returns fallback:** Verify `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env` and run `python backend/scripts/check_gemini.py`.

---

## 9. Model Limitations

- The active ML model (`LogisticRegression-v2-20261223`, 35 features) is trained exclusively on **synthetic** learner trajectories (`1,600` histories). Real-world predictive accuracy is not claimed until sufficient consented real-world `first_unassisted` assessments (`>= 50` samples) are logged via `prediction_logs`.
- See `docs/` (`ARCHITECTURE.md`, `MATHEMATICAL_MODEL.md`, `MACHINE_LEARNING.md`, `API_REFERENCE.md`, `DATABASE_SCHEMA.md`, `USER_GUIDE.md`, `MODEL_CARD.md`, `FUTURE_IMPROVEMENTS.md`) for full technical details.
