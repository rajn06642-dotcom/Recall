# System Architecture — Knowledge Plus

## Overview
Knowledge Plus is a 4-layer adaptive learning and knowledge retention prediction system:
1. **Frontend (`frontend/`):** React 18 + Vite + Tailwind + Recharts + Framer Motion SPA. Communicates via REST (`frontend/src/services/api.js`) with JWT Bearer tokens.
2. **Backend API (`backend/app/main.py`, `backend/app/api/`):** FastAPI application enforcing CORS origin filtering, 1 MB request size limit, secret redaction in logs, sliding-window rate limiting (`LOGIN_LIMITER`, `AI_LIMITER`), and JWT user isolation (`401`/`403`).
3. **Domain & Intelligence Services (`backend/app/services/`, `backend/app/genai/`):**
   - `retention.py`: Adaptive mathematical forgetting engine + deterministic historical replay.
   - `features.py`: Shared 35-feature extraction module ensuring training-serving parity.
   - `ml_service.py`: Trusted artifact loader + adaptive hybrid prediction (`predict_hybrid`).
   - `learner_profile.py`: Regularized `LearnerProfile` and `TopicMemoryState` personalization.
   - `scheduler.py`: Multi-factor spaced-repetition planner (independent of Gemini).
   - `monitoring.py`: Consent-gated pseudonymous `prediction_logs` and drift/calibration monitoring.
   - `genai/`: Gemini quiz generator, blind verifier, study planner, and rule-based/bank fallbacks.
4. **Persistence (`backend/app/repository.py`, `backend/app/mongo_store.py`):** Repository boundary supporting SQLite (with schema migrations `v1`–`v5`) and optional MongoDB Atlas.
5. **Offline ML Pipeline (`ml/`):** `generate_synthetic.py`, `train.py`, `evaluate.py`, `registry.py`, `retrain.py`, `sync_artifacts.py`.
