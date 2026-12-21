# Deployment Guide — Vercel (Frontend) + Cloud Run / Render (Backend)

Follow the exact **3-step deploy order** so CORS and frontend API URLs wire up cleanly:

1. **Deploy the Backend** (Google Cloud Run or Render)
2. **Deploy the Frontend** (Vercel) with `VITE_API_URL` pointing at the backend URL
3. **Update Backend `ALLOWED_ORIGINS`** to include your Vercel frontend URL

---

## (a) Deploy Backend — Google Cloud Run (Recommended)

> Make sure `backend/ml/artifacts/model.joblib` and `backend/ml/artifacts/metrics.json` exist before deploying (already committed/copied from `ml/train.py`).

```bash
cd knowledge-retention-predictor/backend

# 1. Authenticate & select project
gcloud auth login
gcloud config set project YOUR_GCP_PROJECT_ID

# 2. Enable required GCP APIs (if not already enabled)
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com aiplatform.googleapis.com

# 3. Deploy directly from source using backend/Dockerfile
gcloud run deploy knowledge-retention-api \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars "GEMINI_MODEL=gemini-2.5-flash,SEED_DEMO_DATA=true,DATABASE_PATH=/app/data/retention.db,ALLOWED_ORIGINS=http://localhost:5173"
```

Choose **one** AI credential setup on Cloud Run:
- **Vertex AI (preferred on GCP):**
  ```bash
  gcloud run services update knowledge-retention-api \
    --region us-central1 \
    --update-env-vars "GOOGLE_CLOUD_PROJECT=YOUR_GCP_PROJECT_ID,GOOGLE_CLOUD_LOCATION=us-central1"
  ```
- **API Key (Secret Manager recommended):**
  ```bash
  gcloud run services update knowledge-retention-api \
    --region us-central1 \
    --update-env-vars "GEMINI_API_KEY=YOUR_KEY"
  ```

Note the Cloud Run URL returned (e.g., `https://knowledge-retention-api-xxxxx.a.run.app`).
Configure the platform health check path to **`/api/health`**.

---

## (a-alt) Deploy Backend — Render Alternative

1. Push this repo to GitHub (confirm `.env` is NOT committed).
2. In Render Dashboard → **New +** → **Web Service** → select your repo.
3. Configure:
   - **Root Directory:** `knowledge-retention-predictor/backend` (or `backend` if repo root is `knowledge-retention-predictor`)
   - **Runtime:** `Docker`
   - **Health Check Path:** `/api/health`
4. Set Environment Variables (see table in section c).
5. Click **Create Web Service** and copy the Render URL (e.g., `https://knowledge-retention-api.onrender.com`).

---

## (b) Deploy Frontend — Vercel

1. In Vercel Dashboard → **Add New…** → **Project** → import your GitHub repo.
2. Configure:
   - **Root Directory:** `knowledge-retention-predictor/frontend` (or `frontend`)
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add Environment Variable:
   - `VITE_API_URL` = `https://YOUR-BACKEND-URL` *(no trailing slash)*
4. Click **Deploy** (uses `frontend/vercel.json` SPA rewrites so page refreshes work cleanly).
5. Copy your Vercel URL (e.g., `https://knowledge-retention.vercel.app`).

---

## (c) Environment Variables Reference

### Backend (Cloud Run / Render)

| Variable | Example Value | Required | Purpose |
|---|---|:---:|---|
| `GOOGLE_CLOUD_PROJECT` | `my-gcp-project` | One of the two | Vertex AI project ID (preferred on Cloud Run) |
| `GOOGLE_CLOUD_LOCATION` | `us-central1` | With Vertex | Vertex AI region |
| `GEMINI_API_KEY` | `your-key` | One of the two | Local/fallback Gemini API key (`AQ.*` auto-tries Vertex) |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Yes | Model name (never hardcoded) |
| `ALLOWED_ORIGINS` | `https://your-app.vercel.app,http://localhost:5173` | Yes | Comma-separated CORS origins |
| `DATABASE_PATH` | `/app/data/retention.db` | Yes | SQLite file path |
| `SEED_DEMO_DATA` | `true` | Yes (demo) | Auto-seeds 15 demo topics on startup if DB is empty |

### Frontend (Vercel)

| Variable | Example Value | Required | Purpose |
|---|---|:---:|---|
| `VITE_API_URL` | `https://knowledge-retention-api-xxxxx.a.run.app` | Yes | Deployed backend base URL (no trailing slash) |

---

## (d) Step 3 — Update Backend `ALLOWED_ORIGINS`

Once Vercel gives you the live frontend URL, allow it on the backend:

**Cloud Run:**
```bash
gcloud run services update knowledge-retention-api \
  --region us-central1 \
  --update-env-vars "ALLOWED_ORIGINS=https://YOUR-VERCEL-APP.vercel.app,http://localhost:5173"
```

**Render:** Update `ALLOWED_ORIGINS` in the service's **Environment** tab and save (triggers redeploy).

---

## (e) Post-Deploy Smoke Test Checklist

- [ ] `GET https://YOUR-BACKEND-URL/api/health` returns `200 OK`, `ml_model_loaded: true`, and expected `gemini_backend` / `gemini_model`.
- [ ] `GET https://YOUR-BACKEND-URL/api/risk` returns 15 seeded topics with **string `topic_id`**, ISO date strings, and `source: "blend"` on topics with `3+` events.
- [ ] Open `https://YOUR-VERCEL-APP.vercel.app` in an incognito window → Overview loads with KPI cards and no CORS errors in DevTools Console.
- [ ] Refresh directly on the app → `vercel.json` serves `index.html` cleanly (no 404).
- [ ] Click a topic → **Topic Detail** renders both Formula and ML curves.
- [ ] **Revision Plan** → click **Generate Today's Plan** → confirm badge reads **`Gemini AI`** (or honest `Rule-based Fallback`).
- [ ] **Quiz** → generate 5 questions → confirm verified status, submit quiz, verify stability `S` updates and persists on the Overview/Detail view.
- [ ] **Progress** → confirm ML evaluation table (`ROC-AUC`, `Brier Score`, `ECE`), evaluation note, and synthetic-data limitations appear.
- [ ] Verify phone-width layout (responsive hamburger menu works smoothly).

> **Note:** SQLite resets whenever Cloud Run/Render scales to zero or redeploys. `SEED_DEMO_DATA=true` guarantees the live demo always boots with populated data until MongoDB/Postgres is swapped in behind `backend/app/repository.py`.
