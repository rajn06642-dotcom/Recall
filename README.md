# Recall — Study Notes, Retention Predictor & Revision Companion

Recall is a full-stack **Hybrid AI learning platform** that combines deterministic memory science (Ebbinghaus forgetting curves), a calibrated ML recall model, and Gemini-powered study planning & blind-verified quizzes inside a calm editorial workspace.

## Project Structure

```text
knowledge-retention-predictor/
├── backend/                  # FastAPI REST API + AI & ML services
│   ├── app/
│   │   ├── api/              # Route handlers (auth, dashboard, quiz, plan, retention, evaluation)
│   │   ├── genai/            # Gemini client, planner, blind-verified quiz generator, prompts/
│   │   ├── services/         # Retention formula, ML blend, catalog loader, JWT auth
│   │   ├── config.py         # Environment settings
│   │   ├── main.py           # FastAPI entrypoint, CORS, startup seeding
│   │   ├── repository.py     # SQLite data-access layer
│   │   └── schemas.py        # Pydantic request/response models
│   ├── content/              # Topic metadata & graded question bank (4 topics × 3 levels)
│   ├── ml/artifacts/         # Packaged model.joblib & metrics.json for deployment
│   ├── scripts/              # Demo seeders, Gemini health check, live evaluation
│   ├── tests/                # Pytest suite + API contract snapshots
│   ├── Dockerfile            # Production container (Cloud Run / Render)
│   └── requirements.txt      # Backend Python dependencies
├── frontend/                 # React + Vite + Tailwind + Recharts UI (Recall theme)
│   ├── src/
│   │   ├── components/       # Layout shell, charts, UI primitives, feature widgets
│   │   ├── context/          # Auth, Theme, Toast, ErrorBar providers
│   │   ├── pages/            # Landing, Login/Register, Dashboard, Topics, Quiz, Planner, Evaluation
│   │   ├── services/         # API client (supports VITE_USE_MOCKS=true|false|hybrid)
│   │   └── utils/            # Formatters and risk helpers
│   ├── .env.example          # Frontend env template (VITE_API_URL, VITE_USE_MOCKS)
│   └── vercel.json           # SPA rewrite rules for Vercel
├── ml/                       # Synthetic dataset generator, model training & calibration evaluation
│   ├── generate_synthetic.py
│   ├── train.py
│   ├── evaluate.py
│   └── artifacts/            # Trained model.joblib, metrics.json, calibration_plot.png
├── data/                     # Local SQLite database (gitignored)
├── reports/                  # Evaluation report (evaluation.md)
├── .env.example              # Backend env template
├── DEPLOY.md                 # Cloud Run / Render + Vercel deployment guide
└── docker-compose.yml        # Local full-stack container setup
```

## Quick Start (Local Development)

### 1. Backend (FastAPI on `:8000`)
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend (Vite on `:5173`)
```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open **http://127.0.0.1:5173/** in your browser:
- Click **Start your notebook** to register, or **Sign in** → **Continue as demo student** (`demo@knowledgepulse.ai` / `DemoPass123!`).

## ML Pipeline & Tests
```powershell
# Retrain & evaluate ML model (from project root)
.\.venv\Scripts\python.exe -m ml.train
.\.venv\Scripts\python.exe -m ml.evaluate

# Run backend + contract test suite (59 tests)
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# Verify Gemini API connectivity
cd backend
..\.venv\Scripts\python.exe -m scripts.check_gemini
```

## Deployment
See [DEPLOY.md](DEPLOY.md) for step-by-step Cloud Run / Render + Vercel instructions.
