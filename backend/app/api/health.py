"""Health check endpoint exposing Gemini backend and ML model status."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    ml_service = request.app.state.ml_service
    return HealthResponse(
        status="ok",
        gemini_backend=settings.llm_backend,
        gemini_model=settings.gemini_model,
        ml_model_loaded=ml_service.model_loaded,
        ml_model_version=ml_service.model_version,
        ml_status_message=ml_service.status_message,
    )
