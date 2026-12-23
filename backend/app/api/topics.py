"""Topics CRUD, study logging, and topic forgetting-curve detail endpoints.

Calls ONLY functions from app.repository — zero SQL or sqlite3 here.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Request, status

from app.repository import (
    add_topic,
    get_topic_risk_snapshots,
    list_topics,
    log_study,
)
from app.schemas import (
    CurvePointOut,
    RiskItemOut,
    StudyLogCreate,
    StudyLogResponse,
    TopicCreate,
    TopicDetailResponse,
    TopicHistoryItem,
    TopicOut,
    TopicRiskSnapshot,
)
from app.services.retention import (
    RetentionParams,
    build_forgetting_curve,
    classify_risk,
    format_forgetting_window,
)

router = APIRouter(prefix="/api/topics", tags=["topics"])


def _build_risk_item(snap: TopicRiskSnapshot, ml_service) -> RiskItemOut:
    formula_recall = float(snap.retention)
    ml_recall, final_recall, source = ml_service.blend_recall(
        formula_recall=formula_recall,
        difficulty=snap.difficulty,
        events=snap.events,
        days_since_last_review=snap.days_since_revision,
    )
    fw_date = date.fromisoformat(snap.forgetting_window_date)
    return RiskItemOut(
        topic_id=snap.topic_id,
        subject=snap.subject,
        title=snap.title,
        difficulty=snap.difficulty,
        last_revision_date=snap.last_revision_date,
        days_since_revision=snap.days_since_revision,
        stability=round(snap.stability_days, 1),
        formula_recall=round(formula_recall, 4),
        ml_recall=ml_recall,
        final_recall=final_recall,
        tier=classify_risk(final_recall),
        forgetting_window_date=snap.forgetting_window_date,
        forgetting_window=format_forgetting_window(fw_date),
        last_quiz_score_pct=snap.last_quiz_score_pct,
        review_count=snap.review_count,
        source=source,
    )


@router.get("", response_model=list[TopicOut])
def get_topics(request: Request) -> list[TopicOut]:
    rows = list_topics(request.app.state.settings.db_path)
    return [TopicOut(**row) for row in rows]


@router.post("", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
def create_topic(payload: TopicCreate, request: Request) -> TopicOut:
    settings = request.app.state.settings
    params = RetentionParams(
        default_initial_stability=settings.default_initial_stability,
        target_threshold=settings.target_recall_threshold,
    )
    try:
        topic_id = add_topic(
            settings.db_path,
            subject=payload.subject,
            title=payload.title,
            difficulty=payload.difficulty,
            params=params,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    row = next((t for t in list_topics(settings.db_path) if t["id"] == topic_id), None)
    if not row:
        raise HTTPException(status_code=500, detail="Topic created but could not be loaded.")
    return TopicOut(**row)


@router.post("/{topic_id}/study", response_model=StudyLogResponse)
def log_topic_study(
    topic_id: str,
    payload: StudyLogCreate,
    request: Request,
) -> StudyLogResponse:
    settings = request.app.state.settings
    params = RetentionParams(
        default_initial_stability=settings.default_initial_stability,
        target_threshold=settings.target_recall_threshold,
    )
    try:
        new_s = log_study(
            settings.db_path,
            topic_id=topic_id,
            log_date=payload.log_date or date.today().isoformat(),
            activity_type=payload.activity_type,
            self_rating=payload.self_rating,
            params=params,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return StudyLogResponse(
        topic_id=topic_id,
        stability_days=round(new_s, 1),
        message=f"Logged {payload.activity_type}. Updated stability S = {new_s:.1f} days.",
    )


@router.get("/{topic_id}/curve", response_model=TopicDetailResponse)
def get_topic_curve(
    topic_id: str,
    request: Request,
    threshold: float | None = None,
) -> TopicDetailResponse:
    settings = request.app.state.settings
    ml_service = request.app.state.ml_service
    target = threshold if threshold is not None else settings.target_recall_threshold
    if not (0.05 < target < 0.99):
        raise HTTPException(status_code=400, detail="threshold must be between 0.05 and 0.99.")

    params = RetentionParams(
        default_initial_stability=settings.default_initial_stability,
        target_threshold=target,
    )
    snaps = get_topic_risk_snapshots(settings.db_path, params=params)
    snap = next((s for s in snaps if s.topic_id == topic_id), None)
    if snap is None:
        raise HTTPException(status_code=404, detail=f"Topic '{topic_id}' not found.")

    risk_item = _build_risk_item(snap, ml_service)
    anchor = date.fromisoformat(snap.last_revision_date) if snap.last_revision_date else date.today()
    parsed_events = [
        (date.fromisoformat(e[0]), float(e[1]) if e[1] is not None else None, int(e[2]) if e[2] is not None else None)
        for e in snap.events
    ]
    raw_curve = build_forgetting_curve(
        anchor,
        snap.stability_days,
        past_days=14,
        future_days=21,
        events=parsed_events,
        difficulty=snap.difficulty,
        params=params,
    )

    curve_out: list[CurvePointOut] = []
    for pt in raw_curve:
        offset = int(pt["offset_days"])
        f_recall = round(float(pt["retention"]), 4)
        if offset >= 0 and ml_service.model_loaded and len(snap.events) >= 1:
            ml_val, final_val, _ = ml_service.blend_recall(
                formula_recall=f_recall,
                difficulty=snap.difficulty,
                events=snap.events,
                days_since_last_review=float(offset),
            )
        else:
            ml_val = None
            final_val = f_recall
        curve_out.append(
            CurvePointOut(
                date=pt["date"].isoformat(),
                offset_days=offset,
                formula_recall=f_recall,
                ml_recall=ml_val,
                final_recall=final_val,
                segment=str(pt["segment"]),
            )
        )

    history = [
        TopicHistoryItem(
            date=str(h["date"]),
            type=str(h["type"]),
            detail=str(h["detail"]),
            score_pct=h["score_pct"],
        )
        for h in snap.history
    ]

    return TopicDetailResponse(
        topic=risk_item,
        curve=curve_out,
        history=history,
        target_threshold=target,
    )
