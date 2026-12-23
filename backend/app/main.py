"""FastAPI entrypoint serving BOTH:
- Existing `/api/*` endpoints (retention dashboard, ML risk blend, Gemini planner/quiz)
- KnowledgePulse Phase 1 compatibility endpoints (`/auth/*`, `/subjects`, `/topics`,
  `/quiz/*`, `/dashboard/*`, `/predictions/*`, `/plan/*`, `/evaluation/*`)
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import mongo_store
from app.api import health, kp_compat, plan, progress, quiz, risk, topics
from app.config import Settings, load_settings
from app.repository import list_topics
from app.services.catalog import CatalogService
from app.services.ml_service import RetentionMLService
from app.services.rate_limit import RedactSecretsFilter
from scripts.seed_data import seed_database
from scripts.seed_kp_demo import seed_kp_demo_student

logger = logging.getLogger(__name__)
logging.getLogger().addFilter(RedactSecretsFilter())
MAX_REQUEST_BYTES = 1_048_576  # 1 MB request body guard


def _maybe_seed_demo_data(settings: Settings) -> None:
    if not settings.seed_demo_data:
        return
    if not list_topics(settings.db_path):
        added = seed_database(settings.db_path)
        logger.info("SEED_DEMO_DATA=true: seeded %d legacy /api topics", added)
    seed_kp_demo_student(settings.db_path)


def create_app(settings: Settings | None = None) -> FastAPI:
    """App factory allowing tests to inject isolated SQLite & ML paths."""
    resolved = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.ml_service.reload()
        yield
        mongo_store.close_mongo_clients()

    application = FastAPI(
        title="AI-Powered Knowledge Retention Predictor API",
        version="1.1.0",
        lifespan=lifespan,
    )
    application.state.settings = resolved
    application.state.catalog = CatalogService()
    application.state.ml_service = RetentionMLService(
        model_path=resolved.ml_model_path,
        metrics_path=resolved.ml_metrics_path,
    )
    _maybe_seed_demo_data(resolved)

    safe_origins = [o for o in resolved.allowed_origins if o != "*"]
    if len(safe_origins) != len(resolved.allowed_origins):
        logger.warning("Wildcard '*' removed from ALLOWED_ORIGINS because allow_credentials=True.")

    application.add_middleware(
        CORSMiddleware,
        allow_origins=safe_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def enforce_request_size_limit(request: Request, call_next):
        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and int(content_len) > MAX_REQUEST_BYTES:
            return JSONResponse(status_code=413, content={"detail": "Request payload too large (max 1 MB)."})
        return await call_next(request)

    # Existing /api/* routers (kept intact)
    application.include_router(health.router)
    application.include_router(topics.router)
    application.include_router(risk.router)
    application.include_router(plan.router)
    application.include_router(quiz.router)
    application.include_router(progress.router)

    # KnowledgePulse Phase 1 compatibility router
    application.include_router(kp_compat.router)

    return application


app = create_app()
