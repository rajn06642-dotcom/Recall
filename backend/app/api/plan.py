"""Revision plan endpoints (Gemini structured plan + deterministic fallback)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Request

from app.genai.gemini_client import GeminiClient
from app.genai.planner import generate_revision_plan
from app.repository import (
    get_latest_revision_plan,
    get_topic_risk_snapshots,
    save_revision_plan,
)
from app.schemas import PlanGenerateRequest, PlanResponse
from app.services.retention import RetentionParams

router = APIRouter(prefix="/api/plan", tags=["plan"])


@router.post("/generate", response_model=PlanResponse)
def create_plan(payload: PlanGenerateRequest, request: Request) -> PlanResponse:
    settings = request.app.state.settings
    params = RetentionParams(
        default_initial_stability=settings.default_initial_stability,
        target_threshold=settings.target_recall_threshold,
    )
    snapshots = get_topic_risk_snapshots(settings.db_path, params=params)
    if not snapshots:
        raise HTTPException(status_code=400, detail="No topics found. Add a topic first.")

    exam_date_obj = date.fromisoformat(payload.exam_date) if payload.exam_date else None
    client = GeminiClient(settings)
    plan, source = generate_revision_plan(
        snapshots=snapshots,
        daily_budget_minutes=payload.daily_minutes,
        exam_date=exam_date_obj,
        client=client,
    )
    save_revision_plan(settings.db_path, plan, payload.daily_minutes, source)
    return PlanResponse(
        plan=plan,
        source=source,
        daily_budget_minutes=payload.daily_minutes,
    )


@router.get("/latest", response_model=PlanResponse)
def latest_plan(request: Request) -> PlanResponse:
    settings = request.app.state.settings
    saved = get_latest_revision_plan(settings.db_path)
    if not saved:
        raise HTTPException(status_code=404, detail="No revision plan generated yet.")
    plan, source, budget, created_at = saved
    return PlanResponse(
        plan=plan,
        source="gemini" if source == "gemini" else "fallback",
        daily_budget_minutes=budget,
        created_at=created_at,
    )
