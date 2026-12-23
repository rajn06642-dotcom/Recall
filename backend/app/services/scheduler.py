"""Adaptive spaced-repetition and study planning engine (100% deterministic, zero LLM dependency).

Computes transparent priority scores from forgetting risk, overdue days, topic
difficulty/importance, exam proximity, historical mistakes, expected recall gain,
and prerequisite readiness. Supports both daily budget-constrained plans and
7-day workload-balanced weekly schedules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from app.schemas import TopicRiskSnapshot
from app.services.retention import RISK_PRIORITY, compute_forgetting_window, format_forgetting_window

_DEFAULT_MINUTES = {
    "Critical": 25,
    "At Risk": 20,
    "Stable": 15,
    "Mastered": 10,
}

_DEFAULT_METHODS = {
    "Critical": "Active recall + short summary + 6-question quiz",
    "At Risk": "Spaced recall + targeted practice problems",
    "Stable": "Quick flashcard review + mini check",
    "Mastered": "Light maintenance check",
}


@dataclass(frozen=True)
class PriorityWeights:
    """Configurable weights for the transparent revision priority function."""

    w_forgetting_risk: float = 0.32
    w_overdue: float = 0.22
    w_importance: float = 0.14
    w_exam_proximity: float = 0.14
    w_historical_mistakes: float = 0.10
    w_expected_benefit: float = 0.08


DEFAULT_PRIORITY_WEIGHTS = PriorityWeights()


@dataclass(frozen=True)
class ScheduledSession:
    """A single scheduled revision recommendation with full transparent evidence."""

    topic_id: str
    title: str
    risk_tier: str
    estimated_recall_pct: int
    recommended_date: str
    allocated_minutes: int
    recommended_method: str
    why_now: str
    evidence: list[str] = field(default_factory=list)
    priority_score: float = 0.0
    overdue_days: int = 0
    same_day_cram_deferred: bool = False


def estimate_study_duration(snap: TopicRiskSnapshot) -> int:
    """Estimate revision duration in minutes from risk tier and difficulty."""
    base = _DEFAULT_MINUTES.get(snap.risk_tier, 20)
    if snap.difficulty >= 4 and snap.risk_tier in ("Critical", "At Risk"):
        base += 5
    return max(10, min(35, base))


def compute_priority_score(
    snap: TopicRiskSnapshot,
    weights: PriorityWeights = DEFAULT_PRIORITY_WEIGHTS,
    *,
    today: date | None = None,
    exam_date: date | None = None,
    prerequisite_met: bool = True,
) -> tuple[float, dict[str, float]]:
    """Transparent multi-factor priority score in [0, ~1.2] (higher = more urgent)."""
    ref = today or date.today()
    fw_date = date.fromisoformat(snap.forgetting_window_date)
    overdue_days = max(0, (ref - fw_date).days)

    forgetting_risk = max(0.0, min(1.0, 1.0 - float(snap.retention)))
    overdue_factor = min(1.0, overdue_days / 7.0)
    importance_factor = snap.difficulty / 5.0

    exam_factor = 0.0
    if exam_date is not None:
        days_to_exam = max(1, (exam_date - ref).days)
        exam_factor = min(1.0, 14.0 / days_to_exam)

    mistake_factor = 0.0
    if snap.last_quiz_score_pct is not None:
        mistake_factor = max(0.0, min(1.0, (75.0 - float(snap.last_quiz_score_pct)) / 75.0))

    duration = estimate_study_duration(snap)
    benefit_factor = min(1.0, (forgetting_risk * 15.0) / max(10, duration))

    score = (
        weights.w_forgetting_risk * forgetting_risk
        + weights.w_overdue * overdue_factor
        + weights.w_importance * importance_factor
        + weights.w_exam_proximity * exam_factor
        + weights.w_historical_mistakes * mistake_factor
        + weights.w_expected_benefit * benefit_factor
    )
    if not prerequisite_met:
        score *= 0.80  # Defer slightly behind unmet prerequisite

    breakdown = {
        "forgetting_risk": round(forgetting_risk, 3),
        "overdue_factor": round(overdue_factor, 3),
        "importance_factor": round(importance_factor, 3),
        "exam_factor": round(exam_factor, 3),
        "mistake_factor": round(mistake_factor, 3),
        "benefit_factor": round(benefit_factor, 3),
    }
    return round(score, 4), breakdown


def _base_topic_key(topic_id: str) -> str:
    return topic_id.split("::")[0]


def _build_session_item(
    snap: TopicRiskSnapshot,
    *,
    today: date,
    exam_date: date | None,
    target_recall: float,
    weights: PriorityWeights,
    prerequisite_met: bool,
    allocated_minutes: int | None = None,
    scheduled_date: date | None = None,
) -> ScheduledSession:
    fw_date = date.fromisoformat(snap.forgetting_window_date)
    # Recompute forgetting date consistently with requested target_recall if reviewed
    if snap.last_revision_date and snap.review_count > 0:
        fw_date = compute_forgetting_window(
            date.fromisoformat(snap.last_revision_date),
            snap.stability_days,
            threshold=target_recall,
        )
    overdue_days = max(0, (today - fw_date).days)
    score, _ = compute_priority_score(
        snap, weights=weights, today=today, exam_date=exam_date, prerequisite_met=prerequisite_met
    )
    est_min = allocated_minutes if allocated_minutes is not None else estimate_study_duration(snap)
    pct = int(round(snap.retention * 100))

    # Same-day cramming prevention: if reviewed today and recall is already safe, push to forgetting window
    same_day_cram = (
        snap.review_count > 0
        and snap.days_since_revision == 0
        and snap.retention >= target_recall
    )
    rec_date = scheduled_date or (
        max(today + timedelta(days=1), fw_date)
        if same_day_cram
        else (today if overdue_days > 0 else max(today, fw_date))
    )

    evidence: list[str] = [
        f"Estimated recall: {pct}% ({snap.risk_tier})",
        f"Stability: {snap.stability_days:.1f}d · Target: {round(target_recall * 100)}%",
    ]
    if snap.last_quiz_score_pct is not None:
        evidence.append(f"Best/last quiz: {snap.last_quiz_score_pct:.0f}%")
    if overdue_days > 0:
        evidence.append(f"Overdue by {overdue_days} day(s)")
    if exam_date is not None:
        days_left = (exam_date - today).days
        evidence.append(f"Exam in {max(0, days_left)} day(s)")
    if not prerequisite_met:
        evidence.append("Prerequisite review recommended first")

    if snap.review_count == 0:
        why = f"Not studied yet — starting early builds initial stability (est. recall {pct}%)."
    elif same_day_cram:
        why = f"Already reviewed today ({pct}% recall); spaced next check on {rec_date.isoformat()} to avoid cramming."
    elif overdue_days > 0:
        why = (
            f"Overdue by {overdue_days} day(s): recall is {pct}% ({snap.risk_tier}); "
            f"rescheduled for immediate active recall."
        )
    else:
        fw_label = format_forgetting_window(fw_date, today)
        why = (
            f"Recall is {pct}% ({snap.risk_tier}) after {int(snap.days_since_revision)} day(s); "
            f"forgetting window: {fw_label}."
        )

    return ScheduledSession(
        topic_id=snap.topic_id,
        title=snap.title,
        risk_tier=snap.risk_tier,
        estimated_recall_pct=pct,
        recommended_date=rec_date.isoformat(),
        allocated_minutes=est_min,
        recommended_method=_DEFAULT_METHODS.get(snap.risk_tier, "Active recall + practice"),
        why_now=why,
        evidence=evidence,
        priority_score=score,
        overdue_days=overdue_days,
        same_day_cram_deferred=same_day_cram,
    )


def build_adaptive_schedule(
    snapshots: list[TopicRiskSnapshot],
    daily_budget_minutes: int = 45,
    *,
    target_recall: float = 0.70,
    exam_date: date | None = None,
    plan_date: date | None = None,
    weights: PriorityWeights = DEFAULT_PRIORITY_WEIGHTS,
    prerequisites: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Build both a daily budget-safe queue and a 7-day workload-balanced weekly schedule."""
    today = plan_date or date.today()
    budget = max(5, int(daily_budget_minutes))
    prereq_map = prerequisites or {}
    snap_by_id = {s.topic_id: s for s in snapshots}

    def _prereq_met(tid: str) -> bool:
        reqs = prereq_map.get(tid) or []
        for req_id in reqs:
            req_snap = snap_by_id.get(req_id)
            if req_snap and req_snap.retention < target_recall:
                return False
        return True

    # Score all snapshots deterministically
    scored: list[tuple[TopicRiskSnapshot, float, bool]] = []
    for s in snapshots:
        met = _prereq_met(s.topic_id)
        sc, _ = compute_priority_score(
            s, weights=weights, today=today, exam_date=exam_date, prerequisite_met=met
        )
        scored.append((s, sc, met))

    # Strict tier ordering (Critical before At Risk before Stable/Mastered) + priority score tiebreak
    scored.sort(key=lambda row: (RISK_PRIORITY[row[0].risk_tier], -row[1], row[0].forgetting_window_date))

    # Avoid scheduling the same base topic repeatedly ahead of other urgent topics
    daily_items: list[ScheduledSession] = []
    deferred: list[dict[str, str]] = []
    remaining = budget
    seen_base_topics: set[str] = set()

    # Pass 1: diversify across distinct topics first; Pass 2: fill remaining budget
    for allow_repeat_base in (False, True):
        for snap, _, met in scored:
            if any(it.topic_id == snap.topic_id for it in daily_items):
                continue
            base_key = _base_topic_key(snap.topic_id)
            if not allow_repeat_base and base_key in seen_base_topics:
                continue
            desired = estimate_study_duration(snap)
            if remaining >= 5:
                allocated = min(desired, remaining)
                remaining -= allocated
                seen_base_topics.add(base_key)
                daily_items.append(
                    _build_session_item(
                        snap,
                        today=today,
                        exam_date=exam_date,
                        target_recall=target_recall,
                        weights=weights,
                        prerequisite_met=met,
                        allocated_minutes=allocated,
                    )
                )

    scheduled_ids = {it.topic_id for it in daily_items}
    for snap, _, _ in scored:
        if snap.topic_id not in scheduled_ids:
            deferred.append(
                {
                    "topic_id": snap.topic_id,
                    "title": snap.title,
                    "reason": (
                        f"Deferred to stay within the {budget}-minute daily budget "
                        f"(current recall: {round(snap.retention * 100)}%, {snap.risk_tier})."
                    ),
                }
            )

    # 7-day workload-balanced weekly schedule
    weekly_days: dict[str, list[dict[str, Any]]] = {
        (today + timedelta(days=d)).isoformat(): [] for d in range(7)
    }
    day_used_min: dict[str, int] = {iso: 0 for iso in weekly_days}

    for snap, _, met in scored:
        sess = _build_session_item(
            snap,
            today=today,
            exam_date=exam_date,
            target_recall=target_recall,
            weights=weights,
            prerequisite_met=met,
        )
        # Find earliest day >= min(today+6, max(today, rec_date)) with budget capacity
        target_d = min(today + timedelta(days=6), max(today, date.fromisoformat(sess.recommended_date)))
        placed_day: str | None = None
        for offset in range(7):
            cand = today + timedelta(days=offset)
            if cand < target_d:
                continue
            cand_iso = cand.isoformat()
            if day_used_min[cand_iso] + sess.allocated_minutes <= budget or not weekly_days[cand_iso]:
                placed_day = cand_iso
                break
        if placed_day is None:
            # Put on least-loaded day in the week
            placed_day = min(day_used_min.keys(), key=lambda k: day_used_min[k])
        day_used_min[placed_day] += sess.allocated_minutes
        weekly_days[placed_day].append(
            {
                "topic_id": sess.topic_id,
                "title": sess.title,
                "risk_tier": sess.risk_tier,
                "recommended_date": placed_day,
                "allocated_minutes": sess.allocated_minutes,
                "estimated_recall_pct": sess.estimated_recall_pct,
                "recommended_method": sess.recommended_method,
                "why_now": sess.why_now,
                "evidence": sess.evidence,
                "priority_score": sess.priority_score,
            }
        )

    return {
        "plan_date": today.isoformat(),
        "total_minutes": sum(it.allocated_minutes for it in daily_items),
        "daily_budget_minutes": budget,
        "target_recall": target_recall,
        "daily_items": daily_items,
        "deferred_topics": deferred,
        "weekly_schedule": [
            {"date": d_iso, "total_minutes": day_used_min[d_iso], "items": items}
            for d_iso, items in weekly_days.items()
        ],
    }
