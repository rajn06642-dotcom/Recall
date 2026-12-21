"""Quiz generation, submission (updates stability S), and question flagging."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Request

from app.genai.gemini_client import GeminiClient
from app.genai.quiz import build_offline_demo_quiz, generate_quiz
from app.repository import (
    get_topic_risk_snapshots,
    log_quiz_attempt,
    save_flagged_question,
)
from app.schemas import (
    QuizFlagRequest,
    QuizGenerateRequest,
    QuizGenerateResponse,
    QuizStatsOut,
    QuizSubmitRequest,
    QuizSubmitResponse,
)
from app.services.retention import RetentionParams, format_forgetting_window

router = APIRouter(prefix="/api/quiz", tags=["quiz"])


@router.post("/generate", response_model=QuizGenerateResponse)
def create_quiz(payload: QuizGenerateRequest, request: Request) -> QuizGenerateResponse:
    settings = request.app.state.settings
    params = RetentionParams(
        default_initial_stability=settings.default_initial_stability,
        target_threshold=settings.target_recall_threshold,
    )
    snapshots = get_topic_risk_snapshots(settings.db_path, params=params)
    snap = next((s for s in snapshots if s.topic_id == payload.topic_id), None)
    if snap is None:
        raise HTTPException(status_code=404, detail=f"Topic '{payload.topic_id}' not found.")

    questions, stats = generate_quiz(
        subject=snap.subject,
        title=snap.title,
        difficulty=snap.difficulty,
        risk_tier=snap.risk_tier,
        num_questions=payload.n,
        client=GeminiClient(settings),
    )

    if not questions and payload.allow_demo_fallback:
        demo_qs = build_offline_demo_quiz(snap.subject, snap.title, snap.difficulty)[: payload.n]
        note = stats.error_message or "Live Gemini quiz unavailable; loaded offline demo quiz."
        return QuizGenerateResponse(
            topic_id=snap.topic_id,
            subject=snap.subject,
            title=snap.title,
            questions=demo_qs,
            stats=QuizStatsOut(
                requested=payload.n,
                raw_generated=len(demo_qs),
                schema_passed=len(demo_qs),
                schema_rejected=0,
                duplicates_dropped=0,
                verifier_checked=0,
                verifier_agreed=0,
                verifier_dropped=0,
                verified=False,
                source="fallback",
                error_message=None,
                notes=[note],
            ),
        )

    verified = (
        not stats.verifier_skipped_or_failed
        and stats.verifier_checked > 0
        and len(questions) > 0
    )
    return QuizGenerateResponse(
        topic_id=snap.topic_id,
        subject=snap.subject,
        title=snap.title,
        questions=questions,
        stats=QuizStatsOut(
            requested=stats.requested,
            raw_generated=stats.raw_generated,
            schema_passed=stats.schema_passed,
            schema_rejected=stats.schema_rejected,
            duplicates_dropped=stats.duplicates_dropped,
            verifier_checked=stats.verifier_checked,
            verifier_agreed=stats.verifier_agreed,
            verifier_dropped=stats.verifier_dropped,
            verified=verified,
            source="gemini" if stats.source == "gemini" and questions else "fallback",
            error_message=stats.error_message,
            notes=stats.notes,
        ),
    )


@router.post("/submit", response_model=QuizSubmitResponse)
def submit_quiz(payload: QuizSubmitRequest, request: Request) -> QuizSubmitResponse:
    settings = request.app.state.settings
    params = RetentionParams(
        default_initial_stability=settings.default_initial_stability,
        target_threshold=settings.target_recall_threshold,
    )
    try:
        new_s = log_quiz_attempt(
            settings.db_path,
            topic_id=payload.topic_id,
            attempt_date=payload.attempt_date or date.today().isoformat(),
            score_pct=payload.score_pct,
            total_questions=payload.total_questions,
            params=params,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    snapshots = get_topic_risk_snapshots(settings.db_path, params=params)
    updated = next(s for s in snapshots if s.topic_id == payload.topic_id)
    return QuizSubmitResponse(
        topic_id=payload.topic_id,
        score_pct=round(payload.score_pct, 1),
        stability_days=round(new_s, 1),
        new_tier=updated.risk_tier,
        new_recall=round(updated.retention, 4),
        forgetting_window=format_forgetting_window(
            date.fromisoformat(updated.forgetting_window_date)
        ),
    )


@router.post("/flag")
def flag_question(payload: QuizFlagRequest, request: Request) -> dict[str, str]:
    settings = request.app.state.settings
    try:
        flag_id = save_flagged_question(
            settings.db_path,
            topic_id=payload.topic_id,
            stem=payload.stem,
            options=payload.options,
            correct_index=payload.correct_index,
            explanation=payload.explanation,
            reason=payload.reason,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"id": flag_id, "status": "flagged"}
