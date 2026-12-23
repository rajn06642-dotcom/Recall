"""Domain logic extracted from `kp_compat.py` for unit state, streaks, and study boosts."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from app.services.catalog import LEVEL_META, LEVEL_ORDER
from app.services.retention import (
    initial_stability_for_difficulty,
    replay_adaptive_memory,
)
from app.repository import get_student_unit, upsert_unit

FEATURE_LABELS: dict[str, str] = {
    "days_since_last_review": "Days since last revision",
    "review_count": "Total completed reviews",
    "mean_interval_days": "Average spacing interval",
    "last_quiz_score": "Latest quiz accuracy",
    "quiz_score_trend": "Recent quiz score trend",
    "difficulty": "Topic/level difficulty",
    "self_rating_minus_score": "Self-confidence vs score gap",
    "cramming_flag": "Cramming behaviour flag",
}


def compute_streak_days(
    attempts: list[dict[str, Any]],
    sessions: list[dict[str, Any]] | None = None,
) -> int:
    """Compute consecutive active study days ending today or yesterday."""
    active_dates = {str(a["created_at"])[:10] for a in attempts if a.get("created_at")}
    if sessions:
        active_dates.update(str(s["timestamp"])[:10] for s in sessions if s.get("timestamp"))
    if not active_dates:
        return 0
    streak = 0
    cursor = date.today()
    while cursor.isoformat() in active_dates or (
        streak == 0 and (cursor - timedelta(days=1)).isoformat() in active_dates
    ):
        if cursor.isoformat() in active_dates:
            streak += 1
        cursor -= timedelta(days=1)
    return streak


def tier_to_kp_risk(tier: str) -> str:
    if tier == "Critical":
        return "high"
    if tier == "At Risk":
        return "medium"
    return "low"


def compute_unit_state(
    unit: dict[str, object] | None,
    level: str,
    ml_service: Any,
    today: date | None = None,
) -> dict[str, Any]:
    ref = today or date.today()
    diff = int(LEVEL_META[level]["difficulty"])
    raw_events = unit["events"] if unit else []
    parsed_events = [
        (date.fromisoformat(e[0]), float(e[1]) if e[1] is not None else None, int(e[2]) if e[2] is not None else None)
        for e in raw_events if date.fromisoformat(e[0]) <= ref
    ]
    if not parsed_events:
        s0 = initial_stability_for_difficulty(diff)
        return {
            "best_score": None,
            "last_attempt": None,
            "stability_days": round(s0, 1),
            "days_since_revision": None,
            "formula_recall": 0.50,
            "ml_recall": None,
            "final_recall": 0.50,
            "probability": 0.50,
            "retention_estimate": 50,
            "risk": "medium",
            "tier": "At Risk",
            "risk_source": "formula",
            "next_review_at": ref.isoformat(),
            "unlocked": level == "beginner" if not unit else bool(unit["unlocked"]),
            "review_count": 0,
            "events": [],
        }

    if len(parsed_events) != len(raw_events):
        unit = dict(unit, best_score=max((e[1] for e in parsed_events if e[1] is not None), default=None),
                    last_attempt=max(e[0] for e in parsed_events).isoformat())
    state = replay_adaptive_memory(diff, parsed_events, as_of=ref)
    hybrid = ml_service.predict_hybrid(difficulty=diff, events=parsed_events, as_of=ref)
    final_recall = hybrid.final_recall
    tier = hybrid.risk_tier
    kp_risk = tier_to_kp_risk(tier)
    return {
        "best_score": round(float(unit["best_score"])) if unit["best_score"] is not None else None,
        "last_attempt": unit["last_attempt"],
        "stability_days": hybrid.stability_days,
        "days_since_revision": int(state.days_since_last_review),
        "formula_recall": hybrid.formula_recall,
        "ml_recall": hybrid.ml_recall,
        "final_recall": final_recall,
        "formula_weight": hybrid.formula_weight,
        "ml_weight": hybrid.ml_weight,
        "evidence_quality": hybrid.evidence_quality,
        "model_version": hybrid.model_version,
        "explanation_factors": hybrid.explanation_factors,
        "probability": round(max(0.0, min(1.0, 1.0 - final_recall)), 2),
        "retention_estimate": int(round(final_recall * 100)),
        "risk": kp_risk,
        "tier": tier,
        "risk_source": "ml_blend" if hybrid.prediction_source == "blend" else "formula",
        "next_review_at": hybrid.next_review_date,
        "unlocked": bool(unit["unlocked"]) or level == "beginner",
        "review_count": state.review_count,
        "events": parsed_events,
    }


def record_study_boost(
    db_path: Path,
    student_id: str,
    topic_id: str,
    level: str,
) -> None:
    """Update unit stability and last_attempt when a learner logs a study session or completes a plan item."""
    safe_level = level if level in LEVEL_ORDER else "beginner"
    prev_unit = get_student_unit(db_path, student_id, topic_id, safe_level)
    diff = int(LEVEL_META[safe_level]["difficulty"])
    today_iso = date.today().isoformat()
    events = list(prev_unit["events"]) if prev_unit else []
    # Time spent is not a learner-provided confidence rating.
    events.append([today_iso, None, None])
    new_s = replay_adaptive_memory(diff, [(date.fromisoformat(d), sc, rt) for d, sc, rt in events]).stability_days
    upsert_unit(
        db_path,
        student_id,
        topic_id,
        safe_level,
        best_score=prev_unit["best_score"] if prev_unit else None,
        last_attempt=today_iso,
        stability_days=new_s,
        review_count=len(events),
        unlocked=(bool(prev_unit["unlocked"]) if prev_unit else safe_level == "beginner"),
        events=events,
    )
