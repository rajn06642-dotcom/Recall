# Deployment Guide — Knowledge Plus (Recall)

Deploy the backend to **Google Cloud Run** or **Render**, and the frontend to **Vercel**.

---

## 1. Pre-Deployment Checklist

1. Train & sync ML artifacts (`ml/artifacts/` -> `backend/ml/artifacts/`):
   ```bash
   python -m ml.train
   ```
2. Verify backend tests pass:
   ```bash
   python -m pytest backend/tests -q
   ```
3. Verify frontend production build passes:
   ```bash
   cd frontend && npm ci && npm run build
   ```
4. Never commit `.env` or real secrets (`GEMINI_API_KEY`, `MONGODB_URI`, `JWT_SECRET`).

---

## 2. Backend Deployment

### Option A: Render (`backend/Dockerfile`)
- **Root Directory:** `backend`
- **Runtime:** Docker (`backend/Dockerfile` uses `python:3.12-slim`, non-root `appuser`, listens on `$PORT`)
- **Health Check Path:** `/api/health`
- **Required Env Vars:**
  - `JWT_SECRET` (strong random 32+ char string)
  - `ALLOWED_ORIGINS` (set after Vercel deploy, e.g. `https://your-app.vercel.app`)
  - `GEMINI_API_KEY` (and optional `GEMINI_API_KEYS`)
  - `GEMINI_MODEL=gemini-2.5-flash`
  - `MONGODB_URI` & `MONGODB_DB_NAME=recall_db` (recommended for persistent storage across container restarts)
  - `SEED_DEMO_DATA=false` (set `true` only for demo instances)
  - `TRAINING_EXPORT_SALT` (random string for pseudonymous monitoring/export IDs)

### Option B: Google Cloud Run
```bash
gcloud run deploy knowledge-plus-api \
  --source ./backend \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars "GEMINI_MODEL=gemini-2.5-flash,SEED_DEMO_DATA=false"
```
Configure `JWT_SECRET`, `GEMINI_API_KEY`, `MONGODB_URI`, and `ALLOWED_ORIGINS` via Cloud Run Secrets / Environment Variables.

---

## 3. Frontend Deployment (Vercel)

- **Root Directory:** `frontend`
- **Build Command:** `npm run build`
- **Output Directory:** `dist`
- **SPA Routing:** Configured in `frontend/vercel.json`
- **Env Vars:**
  - `VITE_API_URL=https://<your-backend-url>`
  - `VITE_USE_MOCKS=false`
  - `VITE_GOOGLE_CLIENT_ID=<optional-google-oauth-client-id>`

---

## 4. Deployment Order & Smoke Test

1. Deploy **backend** first -> note the live backend URL.
2. Deploy **frontend** on Vercel with `VITE_API_URL` pointing to the backend URL -> note the live Vercel URL.
3. Add the live Vercel URL to `ALLOWED_ORIGINS` on the backend and redeploy/restart.
4. **Smoke Test:**
   - `GET https://<backend>/api/health` returns `status: "ok"` and `ml_model_loaded: true`.
   - Open `https://<frontend>/register`, create an account, complete a quiz, and inspect Dashboard, Retention, Planner, and History.
