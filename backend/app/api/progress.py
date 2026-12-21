"""Progress trends, flagged AI questions, and ML evaluation metrics endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from app.repository import get_progress_series
from app.schemas import (
    FlaggedQuestionOut,
    ProgressQuizPoint,
    ProgressResponse,
    ProgressRetentionPoint,
)
from app.services.retention import RetentionParams

router = APIRouter(prefix="/api", tags=["progress"])


@router.get("/progress", response_model=ProgressResponse)
def get_progress(request: Request, days: int = 30) -> ProgressResponse:
    settings = request.app.state.settings
    params = RetentionParams(
        default_initial_stability=settings.default_initial_stability,
        target_threshold=settings.target_recall_threshold,
    )
    ret_series, quiz_series, flags = get_progress_series(
        settings.db_path, days=days, params=params
    )

    return ProgressResponse(
        retention_series=[
            ProgressRetentionPoint(date=str(p["date"]), avg_retention=p["avg_retention"])
            for p in ret_series
        ],
        quiz_series=[
            ProgressQuizPoint(
                date=str(p["date"]),
                avg_score_pct=p["avg_score_pct"],
                attempts=p["attempts"],
            )
            for p in quiz_series
        ],
        flagged_questions=[FlaggedQuestionOut(**f) for f in flags],
    )


@router.get("/ml/metrics")
def get_ml_metrics(request: Request) -> dict[str, Any]:
    return request.app.state.ml_service.get_metrics()
