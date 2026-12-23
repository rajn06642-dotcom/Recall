"""Hybrid revision planner: Python computes risks, Gemini writes the plan.

If Gemini is unconfigured, fails, or violates budget/ID/priority constraints
after retry, we fall back to a deterministic rule-based plan so the app never
crashes.
"""

from __future__ import annotations

import json
import logging
from datetime import date

from app.genai.gemini_client import GeminiClient, GeminiClientError, load_prompt
from app.services.retention import RISK_PRIORITY
from app.services.scheduler import build_adaptive_schedule
from app.schemas import (
    DeferredTopic,
    RevisionPlan,
    RevisionPlanItem,
    TopicRiskSnapshot,
)

logger = logging.getLogger(__name__)

# Heuristic default session lengths & methods for the rule-based fallback
_DEFAULT_MINUTES = {
    "Critical": 25,
    "At Risk": 20,
    "Stable": 15,
    "Mastered": 10,
}

_DEFAULT_METHODS = {
    "Critical": "Active recall + short summary + 5-question quiz",
    "At Risk": "Spaced recall + practice problems",
    "Stable": "Quick flashcard review + mini quiz",
    "Mastered": "Light maintenance check",
}


def validate_plan_constraints(
    plan: RevisionPlan,
    snapshots: list[TopicRiskSnapshot],
    daily_budget_minutes: int,
) -> list[str]:
    """Validate business rules on a generated RevisionPlan.

    Returns a list of error strings (empty list means valid).
    """
    errors: list[str] = []
    by_id = {s.topic_id: s for s in snapshots}

    if plan.total_minutes > daily_budget_minutes:
        errors.append(
            f"total_minutes ({plan.total_minutes}) exceeds budget ({daily_budget_minutes})."
        )

    seen_ids: set[str] = set()
    highest_priority_seen = -1

    for item in plan.items:
        if item.topic_id not in by_id:
            errors.append(f"Unknown topic_id {item.topic_id} in plan items.")
            continue
        if item.topic_id in seen_ids:
            errors.append(f"Duplicate topic_id {item.topic_id} in plan items.")
        seen_ids.add(item.topic_id)

        actual_snapshot = by_id[item.topic_id]
        # Ensure Critical topics precede Mastered and At Risk topics precede Stable/Mastered
        rank = RISK_PRIORITY[actual_snapshot.risk_tier]
        if (
            actual_snapshot.risk_tier == "Critical"
            and highest_priority_seen == RISK_PRIORITY["Mastered"]
        ):
            errors.append(
                f"Critical topic '{actual_snapshot.title}' appears after a Mastered topic."
            )
        if (
            actual_snapshot.risk_tier == "At Risk"
            and highest_priority_seen >= RISK_PRIORITY["Stable"]
        ):
            errors.append(
                f"At Risk topic '{actual_snapshot.title}' appears after a Stable or Mastered topic."
            )
        highest_priority_seen = max(highest_priority_seen, rank)

        if item.risk_tier != actual_snapshot.risk_tier:
            errors.append(
                f"Topic {item.topic_id} risk_tier '{item.risk_tier}' does not match "
                f"computed tier '{actual_snapshot.risk_tier}'."
            )

    for deferred in plan.deferred_topics:
        if deferred.topic_id not in by_id:
            errors.append(f"Unknown topic_id {deferred.topic_id} in deferred_topics.")

    return errors


def build_fallback_plan(
    snapshots: list[TopicRiskSnapshot],
    daily_budget_minutes: int,
    plan_date: date | None = None,
    exam_date: date | None = None,
) -> RevisionPlan:
    """Create a deterministic, budget-safe revision plan via AdaptiveScheduler."""
    today = plan_date or date.today()
    if not snapshots or daily_budget_minutes < 5:
        return RevisionPlan(
            plan_date=today.isoformat(),
            total_minutes=0,
            strategy_summary="No topics scheduled within the available budget.",
            items=[],
            deferred_topics=[],
        )

    sched = build_adaptive_schedule(
        snapshots,
        daily_budget_minutes=daily_budget_minutes,
        exam_date=exam_date,
        plan_date=today,
    )
    items = [
        RevisionPlanItem(
            topic_id=it.topic_id,
            title=it.title,
            risk_tier=it.risk_tier,  # type: ignore[arg-type]
            allocated_minutes=it.allocated_minutes,
            recommended_method=it.recommended_method,
            focus_subtopics=[f"Core concepts of {it.title}", "Common mistakes"],
            why_now=it.why_now,
        )
        for it in sched["daily_items"]
    ]
    deferred = [DeferredTopic(**d) for d in sched["deferred_topics"]]
    total = sched["total_minutes"]
    exam_note = f" (target exam: {exam_date.isoformat()})" if exam_date else ""
    summary = (
        f"Adaptive spaced-repetition schedule{exam_note}: scheduled {len(items)} highest-priority topic(s) "
        f"for {total} of {daily_budget_minutes} minutes, deferring {len(deferred)}."
    )
    return RevisionPlan(
        plan_date=today.isoformat(),
        total_minutes=total,
        strategy_summary=summary,
        items=items,
        deferred_topics=deferred,
    )


def generate_revision_plan(
    snapshots: list[TopicRiskSnapshot],
    daily_budget_minutes: int,
    exam_date: date | None = None,
    plan_date: date | None = None,
    client: GeminiClient | None = None,
) -> tuple[RevisionPlan, str]:
    """Generate a validated revision plan via Gemini, falling back safely on error.

    Returns:
        Tuple of (RevisionPlan, source) where source is 'gemini' or 'fallback'.
    """
    today = plan_date or date.today()
    if not snapshots or daily_budget_minutes < 5:
        return (
            build_fallback_plan(snapshots, daily_budget_minutes, today, exam_date),
            "fallback",
        )

    # Privacy-first payload: ONLY topic metadata & Python-computed risk metrics (no PII)
    facts_table = [
        {
            "topic_id": s.topic_id,
            "subject": s.subject,
            "title": s.title,
            "difficulty": s.difficulty,
            "retention_pct": round(s.retention * 100, 1),
            "risk_tier": s.risk_tier,
            "days_since_revision": int(s.days_since_revision),
            "forgetting_window_date": s.forgetting_window_date
            if isinstance(s.forgetting_window_date, str)
            else s.forgetting_window_date.isoformat(),
            "last_quiz_score_pct": s.last_quiz_score_pct,
        }
        for s in sorted(
            snapshots,
            key=lambda x: (RISK_PRIORITY[x.risk_tier], x.retention),
        )
    ]

    prompt_template = load_prompt("revision_plan.md")
    prompt = prompt_template.format(
        plan_date=today.isoformat(),
        daily_budget_minutes=daily_budget_minutes,
        exam_date=exam_date.isoformat() if exam_date else "None provided",
        topics_json=json.dumps(facts_table, indent=2),
    )

    llm = client or GeminiClient()
    if not llm.is_configured:
        return (
            build_fallback_plan(snapshots, daily_budget_minutes, today, exam_date),
            "fallback",
        )

    # Allow 1 corrective attempt if Gemini violates budget/ID/priority rules
    last_issues: list[str] = []
    for attempt in range(2):
        full_prompt = prompt
        if last_issues:
            full_prompt += (
                "\n\nPREVIOUS ATTEMPT FAILED VALIDATION. FIX ALL ISSUES:\n- "
                + "\n- ".join(last_issues)
            )
        try:
            plan = llm.generate_structured(
                prompt=full_prompt,
                schema=RevisionPlan,
                temperature=0.15,
            )
            issues = validate_plan_constraints(plan, snapshots, daily_budget_minutes)
            if not issues:
                return plan, "gemini"
            last_issues = issues
            logger.warning("Revision plan failed validation (attempt %d): %s", attempt + 1, issues)
        except (GeminiClientError, Exception) as exc:
            logger.warning("Gemini planner error; using fallback: %s", exc)
            break

    return (
        build_fallback_plan(snapshots, daily_budget_minutes, today, exam_date),
        "fallback",
    )
