# Final End-to-End Test & Verification Report — Knowledge Plus

**Date:** 2026-12-23  
**Environment:** Windows 11, Python 3.14.3 (`.venv`), Node/Vite v8.4.4, isolated SQLite test databases (`tmp_path` / `scratch/e2e_test.db`), zero modifications to existing learner data.

---

## 1. Executive Summary

All backend unit, integration, contract, security, monitoring, and ML tests pass (**101 passed, 0 failed, 0 skipped** in `25.13s`). Both `python -m ml.train` and `python -m ml.evaluate` executed cleanly on learner-disjoint splits. The frontend production build (`npm ci` + `npm run build`) succeeded (`✓ built in 2.02s`). Live browser E2E testing against an isolated backend caught a React hook-order crash in `LoginPage.jsx` and `RegisterPage.jsx` during post-auth redirect; both files were fixed, rebuilt, and re-verified with zero console errors.

---

## 2. Test Execution Summary

| Suite / Command | Result | Scope & Notes |
| :--- | :--- | :--- |
| `.venv\Scripts\python.exe -m pytest backend\tests --tb=short -q` | **101 passed, 0 failed, 0 skipped** (`25.13s`, 2 sklearn deprecation warnings) | Covers retention engine, adaptive features & parity, learner profile, adaptive scheduler, adaptive GenAI + fallbacks, API contracts, security & rate limiting, consent & prediction monitoring, and isolated retraining/promotion/rollback. |
| `.venv\Scripts\python.exe -m ml.train` | **Passed** (`exit 0`) | Trained & calibrated `LogisticRegression-v2-20261223` (35 features) and synced `ml/artifacts/` -> `backend/ml/artifacts/`. |
| `.venv\Scripts\python.exe -m ml.evaluate` | **Passed** (`exit 0`) | Evaluated 9 baselines/models on identical learner-disjoint splits and generated `ml/artifacts/calibration_plot.png`. |
| `npm ci` (in `frontend/`) | **Passed** (`exit 0`, `added 91 packages in 28s`) | Clean dependency install after stopping Vite file lock. |
| `npm run build` (in `frontend/`) | **Passed** (`exit 0`, `✓ built in 2.02s`) | Production bundle built cleanly after final `LoginPage.jsx` / `RegisterPage.jsx` fix. |
| Live Browser E2E (`http://localhost:5173`) | **Passed** (after fixing 2 hook-order defects) | Verified Register, Dashboard, Topics, Topic Detail, Study Session Logging, Quiz (AI) + Submission, Results, History, Retention, Planner, AI Tutor, Mobile (`390x844`), Logout, and Login. |

### Defect Found & Fixed During E2E Testing
- **Defect:** `RegisterPage.jsx` and `LoginPage.jsx` had `if (isAuthenticated) return <Navigate to="/" replace />` *before* `handleGoogleCredential = useCallback(...)`. During framer-motion's exit transition, setting `isAuthenticated = true` triggered `Rendered fewer hooks than expected` and rendered a blank screen until manual reload.
- **Fix:** Moved `if (isAuthenticated) return <Navigate to="/" replace />` below all React hooks (`useCallback`) in both `frontend/src/pages/LoginPage.jsx` and `frontend/src/pages/RegisterPage.jsx`.
- **Re-verification:** Rebuilt frontend (`✓ built in 2.02s`) and re-ran Register -> Sign out -> Login in the live browser with zero reloads and zero console errors.

### Tests Not Executed / Skipped
- **API failure recovery UI banner:** Verified via offline backend contract/fallback tests (`pytest`) rather than killing the live backend mid-browser-session.
- **Google OAuth popup flow:** Not executed live in headless browser (requires interactive Google account login); `POST /auth/google` backend verification is covered.

---

## 3. ML Evaluation Results (Synthetic Learner-Disjoint Split)

> **Disclosure:** All ML metrics below are measured on **synthetic** learner-topic trajectories (`1,600` histories). Real-world learner generalization is not claimed until sufficient consented real assessments are collected.

| Model | ROC-AUC | PR-AUC | Brier Score | ECE | Accuracy | F1 Macro |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Constant Baseline | 0.5000 | 0.5587 | 0.2466 | 0.0045 | 0.5587 | 0.3585 |
| Ebbinghaus Baseline | 0.7049 | 0.7246 | 0.2625 | 0.2042 | 0.6266 | 0.5534 |
| Adaptive Mathematical | 0.6986 | 0.7197 | 0.2691 | 0.2146 | 0.6238 | 0.5467 |
| **LogisticRegression (Selected)** | **0.7680** | **0.7908** | **0.1939** | **0.0228** | **0.7057** | **0.6943** |
| RandomForest | 0.7664 | 0.7899 | 0.1949 | 0.0293 | 0.7043 | 0.6965 |
| GradientBoosting | 0.7629 | 0.7874 | 0.1959 | 0.0096 | 0.6996 | 0.6911 |
| HistGradientBoosting | 0.7611 | 0.7818 | 0.1967 | 0.0354 | 0.6982 | 0.6906 |
| GradientBoosting (Calibrated) | 0.7629 | 0.7874 | 0.1962 | 0.0159 | 0.7010 | 0.6927 |
| Weighted Ensemble (0.25 LR + 0.75 GB) | 0.7665 | 0.7915 | 0.1945 | 0.0160 | 0.7047 | 0.6959 |

---

## 4. Measured Performance & Bundle Sizes

Measured on an isolated temporary SQLite database and FastAPI `TestClient` (`scratch/perf_bench.py`) using `LogisticRegression-v2-20261223`:

- **Model Loading Time (`RetentionMLService`):** `2.70 ms`
- **Hybrid Prediction Latency (`predict_hybrid`, 50-call avg):** `285.08 ms`
- **Database Query Performance (20-call avg):**
  - `list_student_units`: `5.28 ms`
  - `list_kp_attempts`: `6.24 ms`
- **API Response Times:**
  - `GET /api/health`: `24.31 ms`
  - `GET /quiz/{topic}` (bank): `33.95 ms`
  - `GET /monitoring/summary`: `35.47 ms`
  - `GET /dashboard/{id}`: `46.91 ms`
  - `GET /predictions/{id}/{topic}`: `64.59 ms`
  - `GET /plan/{id}`: `102.08 ms`
  - `POST /quiz/submit`: `203.41 ms`
  - `POST /auth/register` (PBKDF2 310k rounds): `762.77 ms`
- **Frontend Production Bundle (`vite build`, 3,390 modules):**
  - `dist/index.html`: `1.38 kB` (gzip `0.67 kB`)
  - `dist/assets/index-CXQNOKOD.css`: `65.40 kB` (gzip `12.74 kB`)
  - Largest JS chunks: `index-BIt6MaKw.js` (`484.88 kB`, gzip `160.07 kB`), `CartesianChart-Dn2s3A38.js` (`396.71 kB`, gzip `112.32 kB`), `CodeBlock-fE31hiB_.js` (`87.50 kB`, gzip `27.57 kB`)

---

## 5. Before vs. After Comparison

| Area | Before Upgrade | After Upgrade |
| :--- | :--- | :--- |
| **Retention Math** | Basic exponential formula; same-day cramming & 0% quiz edge cases | Adaptive memory model with same-day diminishing returns, failure decay, deterministic replay, and power-law/exponential evaluation |
| **ML Pipeline** | 8 features, uncalibrated GBM, `Brier = 0.202`, `ROC-AUC = 0.754` | 35 leak-free shared features, calibrated `LogisticRegression-v2-20261223`, `Brier = 0.1939`, `ROC-AUC = 0.7680`, `ECE = 0.0228` |
| **Hybrid Prediction** | Hardcoded 50:50 blend | Adaptive evidence-weighted hybrid (`ml_service.py`) with OOD/missingness/NaN guards and unified curve/date |
| **Personalization & Planning** | Static per-unit state, basic planner | `LearnerProfile` + `TopicMemoryState` with shrinkage, adaptive spaced-repetition `scheduler.py` |
| **Security & Monitoring** | Hardcoded dev JWT fallback, no rate limits, no prediction logging | Ephemeral dev JWT, PBKDF2 310k rounds, sliding-window rate limiters, log secret redaction, 1 MB payload cap, trusted ML paths, consent-gated pseudonymous `prediction_logs`, offline `retrain.py` + `registry.json` rollback |
| **Test Coverage** | 60–90 tests | **101 passing backend/ML/security/monitoring tests** + live browser E2E verification |

---

## 6. Remaining Limitations

1. **Synthetic Training Data:** `LogisticRegression-v2-20261223` is trained solely on synthetic data until >= 50 consented real-world `first_unassisted` assessments are logged.
2. **Legacy `/api/*` Routes:** Unauthenticated legacy `/api/*` routes remain enabled for backward compatibility; restrict or disable them in production if not needed.
3. **In-Memory Rate Limiting:** `SlidingWindowLimiter` is per-process; multi-worker deployments should back rate limiting with Redis.
4. **Minor Modal Layout Note:** At ~`844px` tablet width, the fixed left sidebar slightly overlaps the left edge of the centered `"Log study session"` modal on Dashboard (`390px` mobile and desktop widths are unaffected).
