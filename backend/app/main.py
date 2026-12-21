"""FastAPI entrypoint serving BOTH:
- Existing `/api/*` endpoints (retention dashboard, ML risk blend, Gemini planner/quiz)
- KnowledgePulse Phase 1 compatibility endpoints (`/auth/*`, `/subjects`, `/topics`,
  `/quiz/*`, `/dashboard/*`, `/predictions/*`, `/plan/*`, `/evaluation/*`)
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health, kp_compat, plan, progress, quiz, risk, topics
from app.config import Settings, load_settings
from app.repository import list_topics
from app.services.catalog import CatalogService
from app.services.ml_service import RetentionMLService
from scripts.seed_data import seed_database
from scripts.seed_kp_demo import seed_kp_demo_student

logger = logging.getLogger(__name__)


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
        _maybe_seed_demo_data(resolved)
        app.state.ml_service.reload()
        yield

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

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved.allowed_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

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
