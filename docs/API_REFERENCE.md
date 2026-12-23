# API Reference — Knowledge Plus

Base URL (local): `http://127.0.0.1:8000`

## Health & Evaluation
- `GET /api/health` — Backend status, active Gemini backend/model, ML model load status & version.
- `GET /evaluation/model` — Model comparison metrics, calibration bins, confusion matrix, feature importance, limitations.
- `GET /evaluation/system` — Live GenAI + quiz-bank system evaluation summary.

## Authentication (JWT Bearer)
- `POST /auth/register` — `{name, email, password}` -> `{token, student}`
- `POST /auth/login` — `{email, password}` -> `{token, student}` (rate-limited: 10/300s)
- `POST /auth/google` — `{credential}` -> `{token, student}`

## Topics, Quizzes & Attempts
- `GET /subjects`, `GET /topics`, `GET /topics/{topic_id}` — Catalog metadata, study materials, and learner level progress.
- `GET /quiz/{topic_id}?level&count&source&placement` — Generates AI (with blind verifier + bank fallback) or bank quiz without exposing answer keys.
- `POST /quiz/submit` — Server-side grading (`mcq`, `multi_select`, `scenario`, `code_output`, `bug_fix`, `case_study`), stability update, level unlock, and updated ML prediction.
- `GET /attempts/student/{student_id}?limit=50&offset=0` — Paginated attempt history (owner-only `403`).
- `GET /attempts/{attempt_id}` — Detailed attempt review (owner-only `403`).

## Retention, Scheduling, Profiling & AI Tutor
- `GET /dashboard/{student_id}` — Aggregated mastery matrix, KPIs, accuracy trend, streak, and behaviour insights.
- `GET /predictions/{student_id}/{topic_id}?level` — Hybrid prediction, 30-day forgetting curve, feature weights, and evidence factors.
- `GET /plan/{student_id}`, `POST /plan/{student_id}/regenerate`, `POST /plan/{item_id}/complete` — Adaptive revision queue.
- `GET /profile/{student_id}`, `GET /profile/{student_id}/topics/{topic_id}` — Regularized learner profile & topic memory state.
- `POST /learning-sessions`, `GET /learning-sessions/{student_id}` — Study session logging.
- `POST /llm/explain`, `POST /ai/chat`, `POST /ai/analyze-syllabus` — Rate-limited AI tutor & syllabus analysis.

## Privacy & Model Monitoring
- `GET /privacy/consent`, `POST /privacy/consent` — Opt-in/opt-out & log purge for pseudonymous monitoring.
- `GET /privacy/export`, `DELETE /privacy/delete` — Full learner data export and account + pseudonymous log deletion.
- `GET /monitoring/summary?data_source&attempt_kind` — Brier, ECE, feature drift, missingness, history-bucket breakdown, sufficiency status.
