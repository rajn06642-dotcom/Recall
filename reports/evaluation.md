# Live Evaluation Report — Knowledge Retention Predictor

- **Date:** 2026-12-20
- **Mode:** LIVE (vertex-ai-api-key, model=gemini-2.5-flash)

## 1. Revision Planner Evaluation (5 Learner Profiles)

- **Gemini Live Plans:** 5/5
- **Schema Pass Rate:** 5/5 (100%)
- **Budget Compliance Rate:** 5/5 (100%)

| Profile | Budget (min) | Scheduled (min) | Source | Schema Valid | Budget OK | Issues | Notes |
|---|---:|---:|---|:---:|:---:|---:|---|
| Tight budget (30m) — exam cram | 30 | 30 | **gemini** | Yes | Yes | 0 | Gemini passed schema & constraints |
| Standard day (60m) — mixed tiers | 60 | 60 | **gemini** | Yes | Yes | 0 | Gemini passed schema & constraints |
| Weekend sprint (120m) — backlog | 120 | 120 | **gemini** | Yes | Yes | 0 | Gemini passed schema & constraints |
| Light check-in (20m) — mostly mastered | 20 | 20 | **gemini** | Yes | Yes | 0 | Gemini passed schema & constraints |
| Cold-start student (45m) — unstudied | 45 | 45 | **gemini** | Yes | Yes | 0 | Gemini passed schema & constraints |

## 2. Quiz Generation & Blind Verification (3 Topics × 5 Questions)

- **Gemini Live Quizzes:** 3/3
- **Schema Pass Rate:** 15/15 (100.0%)
- **Duplicate Rate:** 0/15 (0.0%)
- **Blind Verifier Agreement Rate:** 15/15 (100.0%)

| Topic | Source | Req | Kept | Verified | Schema Pass | Dup Rate | Verifier Agree | Notes |
|---|---|---:|---:|:---:|---:|---:|---:|---|
| Gradient Descent & Learning Rates | **gemini** | 5 | 5 | Yes | 100.0% | 0.0% | 100.0% | Gemini generated & blind-verified |
| Binary Search Trees | **gemini** | 5 | 5 | Yes | 100.0% | 0.0% | 100.0% | Gemini generated & blind-verified |
| SQL Joins & Subqueries | **gemini** | 5 | 5 | Yes | 100.0% | 0.0% | 100.0% | Gemini generated & blind-verified |

> **Honesty Note:** Each row explicitly records whether output came from `gemini` or `fallback`. For `AQ.*` API keys, `GeminiClient` tries `vertexai=True` first and falls back to the standard Generative Language endpoint if `aiplatform.googleapis.com` is disabled (`403 SERVICE_DISABLED`) on the GCP project.
