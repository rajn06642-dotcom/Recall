"""Offline unit tests for the hybrid revision planner and fallback (string IDs)."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock

from app.genai.gemini_client import GeminiClientError
from app.genai.planner import (
    build_fallback_plan,
    generate_revision_plan,
    validate_plan_constraints,
)
from app.schemas import RevisionPlan, TopicRiskSnapshot


def _sample_snapshots() -> list[TopicRiskSnapshot]:
    today = date(2026, 12, 20)
    return [
        TopicRiskSnapshot(
            topic_id="t-1",
            subject="ML",
            title="Gradient Descent",
            difficulty=4,
            last_revision_date=(today - timedelta(days=12)).isoformat(),
            days_since_revision=12,
            stability_days=8.0,
            retention=0.22,
            risk_tier="Critical",
            forgetting_window_date=(today - timedelta(days=9)).isoformat(),
            last_quiz_score_pct=45.0,
            review_count=2,
        ),
        TopicRiskSnapshot(
            topic_id="t-2",
            subject="SQL",
            title="Indexing",
            difficulty=3,
            last_revision_date=(today - timedelta(days=6)).isoformat(),
            days_since_revision=6,
            stability_days=10.0,
            retention=0.55,
            risk_tier="At Risk",
            forgetting_window_date=(today - timedelta(days=2)).isoformat(),
            last_quiz_score_pct=65.0,
            review_count=2,
        ),
        TopicRiskSnapshot(
            topic_id="t-3",
            subject="DSA",
            title="Arrays",
            difficulty=1,
            last_revision_date=(today - timedelta(days=1)).isoformat(),
            days_since_revision=1,
            stability_days=18.0,
            retention=0.95,
            risk_tier="Mastered",
            forgetting_window_date=(today + timedelta(days=5)).isoformat(),
            last_quiz_score_pct=96.0,
            review_count=4,
        ),
    ]


def test_fallback_respects_budget_and_priority() -> None:
    snapshots = _sample_snapshots()
    plan = build_fallback_plan(snapshots, daily_budget_minutes=40, plan_date=date(2026, 12, 20))

    assert plan.total_minutes <= 40
    assert plan.items[0].risk_tier == "Critical"
    assert len(plan.deferred_topics) >= 1
    assert validate_plan_constraints(plan, snapshots, daily_budget_minutes=40) == []


def test_planner_falls_back_on_gemini_failure() -> None:
    snapshots = _sample_snapshots()
    mock_client = MagicMock()
    mock_client.is_configured = True
    mock_client.generate_structured.side_effect = GeminiClientError("timeout")

    plan, source = generate_revision_plan(
        snapshots,
        daily_budget_minutes=45,
        plan_date=date(2026, 12, 20),
        client=mock_client,
    )
    assert source == "fallback"
    assert plan.total_minutes <= 45
    assert plan.items[0].topic_id == "t-1"


def test_planner_rejects_over_budget_and_critical_after_mastered() -> None:
    snapshots = _sample_snapshots()
    bad_plan = RevisionPlan(
        plan_date="2026-12-20",
        total_minutes=60,
        strategy_summary="Over budget and wrong order.",
        items=[
            {
                "topic_id": "t-3",
                "title": "Arrays",
                "risk_tier": "Mastered",
                "allocated_minutes": 30,
                "recommended_method": "Quick review",
                "why_now": "Mastered topic placed first incorrectly.",
            },
            {
                "topic_id": "t-1",
                "title": "Gradient Descent",
                "risk_tier": "Critical",
                "allocated_minutes": 30,
                "recommended_method": "Deep recall",
                "why_now": "Recall is only 22%.",
            },
        ],
    )
    errors = validate_plan_constraints(bad_plan, snapshots, daily_budget_minutes=45)
    assert any("exceeds budget" in e for e in errors)
    assert any("appears after a Mastered" in e for e in errors)


def test_planner_rejects_at_risk_after_stable_or_mastered() -> None:
    today = date(2026, 12, 20)
    snapshots = [
        TopicRiskSnapshot(
            topic_id="s-1",
            subject="ML",
            title="Bias-Variance",
            difficulty=3,
            last_revision_date=(today - timedelta(days=5)).isoformat(),
            days_since_revision=5,
            stability_days=20.0,
            retention=0.78,
            risk_tier="Stable",
            forgetting_window_date=(today + timedelta(days=2)).isoformat(),
            review_count=2,
        ),
        TopicRiskSnapshot(
            topic_id="s-2",
            subject="SQL",
            title="Normalization",
            difficulty=3,
            last_revision_date=(today - timedelta(days=8)).isoformat(),
            days_since_revision=8,
            stability_days=16.0,
            retention=0.60,
            risk_tier="At Risk",
            forgetting_window_date=(today - timedelta(days=2)).isoformat(),
            review_count=2,
        ),
        TopicRiskSnapshot(
            topic_id="s-3",
            subject="DSA",
            title="Hash Tables",
            difficulty=2,
            last_revision_date=(today - timedelta(days=1)).isoformat(),
            days_since_revision=1,
            stability_days=30.0,
            retention=0.95,
            risk_tier="Mastered",
            forgetting_window_date=(today + timedelta(days=10)).isoformat(),
            review_count=4,
        ),
    ]
    bad_after_stable = RevisionPlan(
        plan_date="2026-12-20",
        total_minutes=35,
        strategy_summary="Wrong ordering: At Risk placed after Stable.",
        items=[
            {
                "topic_id": "s-1",
                "title": "Bias-Variance",
                "risk_tier": "Stable",
                "allocated_minutes": 15,
                "recommended_method": "Flashcards",
                "why_now": "Still stable at 78%.",
            },
            {
                "topic_id": "s-2",
                "title": "Normalization",
                "risk_tier": "At Risk",
                "allocated_minutes": 20,
                "recommended_method": "Active recall",
                "why_now": "Overdue by 2 days at 60%.",
            },
        ],
    )
    errs_stable = validate_plan_constraints(bad_after_stable, snapshots, daily_budget_minutes=45)
    assert any("At Risk topic 'Normalization' appears after a Stable or Mastered topic." in e for e in errs_stable)

    bad_after_mastered = RevisionPlan(
        plan_date="2026-12-20",
        total_minutes=30,
        strategy_summary="Wrong ordering: At Risk placed after Mastered.",
        items=[
            {
                "topic_id": "s-3",
                "title": "Hash Tables",
                "risk_tier": "Mastered",
                "allocated_minutes": 10,
                "recommended_method": "Quick check",
                "why_now": "Mastered at 95%.",
            },
            {
                "topic_id": "s-2",
                "title": "Normalization",
                "risk_tier": "At Risk",
                "allocated_minutes": 20,
                "recommended_method": "Active recall",
                "why_now": "Overdue by 2 days at 60%.",
            },
        ],
    )
    errs_mastered = validate_plan_constraints(bad_after_mastered, snapshots, daily_budget_minutes=45)
    assert any("At Risk topic 'Normalization' appears after a Stable or Mastered topic." in e for e in errs_mastered)


def test_planner_returns_gemini_plan_when_valid() -> None:
    snapshots = _sample_snapshots()
    valid_plan = RevisionPlan(
        plan_date="2026-12-20",
        total_minutes=40,
        strategy_summary="Focus on Gradient Descent first, then Indexing.",
        items=[
            {
                "topic_id": "t-1",
                "title": "Gradient Descent",
                "risk_tier": "Critical",
                "allocated_minutes": 25,
                "recommended_method": "Active recall + examples",
                "focus_subtopics": ["Learning rate"],
                "why_now": "Recall is 22% after 12 days.",
            },
            {
                "topic_id": "t-2",
                "title": "Indexing",
                "risk_tier": "At Risk",
                "allocated_minutes": 15,
                "recommended_method": "Short quiz",
                "focus_subtopics": ["B-Trees"],
                "why_now": "Recall is 55%, already past forgetting window.",
            },
        ],
        deferred_topics=[
            {"topic_id": "t-3", "title": "Arrays", "reason": "Mastered at 95% recall."}
        ],
    )
    mock_client = MagicMock()
    mock_client.is_configured = True
    mock_client.generate_structured.return_value = valid_plan

    plan, source = generate_revision_plan(
        snapshots,
        daily_budget_minutes=45,
        plan_date=date(2026, 12, 20),
        client=mock_client,
    )
    assert source == "gemini"
    assert plan.total_minutes == 40
