"""Tests for the Adaptive Spaced Repetition & Study Planning Engine."""

from __future__ import annotations

from datetime import date, timedelta

from app.schemas import TopicRiskSnapshot
from app.services.scheduler import (
    PriorityWeights,
    build_adaptive_schedule,
    compute_priority_score,
)


def _snap(
    topic_id: str,
    title: str,
    *,
    tier: str = "At Risk",
    retention: float = 0.60,
    difficulty: int = 3,
    days_since: float = 4.0,
    fw_offset_days: int = 1,
    review_count: int = 2,
    last_score: float | None = 65.0,
    today: date = date(2026, 12, 23),
) -> TopicRiskSnapshot:
    return TopicRiskSnapshot(
        topic_id=topic_id,
        subject="STEM",
        title=title,
        difficulty=difficulty,
        last_revision_date=(today - timedelta(days=int(days_since))).isoformat() if review_count > 0 else None,
        days_since_revision=days_since,
        stability_days=10.0,
        retention=retention,
        risk_tier=tier,  # type: ignore[arg-type]
        forgetting_window_date=(today + timedelta(days=fw_offset_days)).isoformat(),
        last_quiz_score_pct=last_score,
        review_count=review_count,
    )


def test_limited_budget_overdue_rescheduling_and_diversification() -> None:
    today = date(2026, 12, 23)
    snaps = [
        _snap("python::beginner", "Python Beginner", tier="Critical", retention=0.35, days_since=8.0, fw_offset_days=-4, last_score=40.0, today=today),
        _snap("python::intermediate", "Python Intermediate", tier="Critical", retention=0.42, fw_offset_days=-1, last_score=48.0, today=today),
        _snap("sql::beginner", "SQL Beginner", tier="Critical", retention=0.40, fw_offset_days=-2, last_score=45.0, today=today),
        _snap("ml::beginner", "ML Beginner", tier="Mastered", retention=0.92, fw_offset_days=8, last_score=95.0, today=today),
    ]
    res = build_adaptive_schedule(snaps, daily_budget_minutes=50, plan_date=today)
    assert res["total_minutes"] <= 50
    daily = res["daily_items"]
    assert len(daily) == 2
    # Diversification picks Python Beginner and SQL Beginner before repeating Python Intermediate
    assert [it.topic_id for it in daily] == ["python::beginner", "sql::beginner"]
    # Overdue items are rescheduled to today with overdue_days > 0
    assert daily[0].recommended_date == today.isoformat()
    assert daily[0].overdue_days == 4
    assert len(res["deferred_topics"]) == 2
    assert len(res["weekly_schedule"]) == 7


def test_exam_proximity_prerequisites_and_cramming_prevention() -> None:
    today = date(2026, 12, 23)
    s_at_risk = _snap("dsa::beginner", "DSA Beginner", tier="At Risk", retention=0.60, today=today)
    sc_far, _ = compute_priority_score(s_at_risk, today=today, exam_date=today + timedelta(days=40))
    sc_near, _ = compute_priority_score(s_at_risk, today=today, exam_date=today + timedelta(days=3))
    assert sc_near > sc_far

    # Unmet prerequisite reduces priority
    sc_met, _ = compute_priority_score(s_at_risk, today=today, prerequisite_met=True)
    sc_unmet, _ = compute_priority_score(s_at_risk, today=today, prerequisite_met=False)
    assert sc_met > sc_unmet

    # Same-day reviewed topic with safe recall is deferred past today to prevent cramming
    s_today = _snap("pandas::beginner", "Pandas Beginner", tier="Stable", retention=0.82, days_since=0.0, fw_offset_days=5, review_count=2, today=today)
    sched = build_adaptive_schedule([s_today], daily_budget_minutes=45, target_recall=0.70, plan_date=today)
    item = sched["daily_items"][0]
    assert item.same_day_cram_deferred is True
    assert item.recommended_date > today.isoformat()


def test_cold_start_and_custom_weights() -> None:
    today = date(2026, 12, 23)
    cold = _snap("fastapi::beginner", "FastAPI Beginner", tier="At Risk", retention=0.50, days_since=0.0, fw_offset_days=0, review_count=0, last_score=None, today=today)
    sched = build_adaptive_schedule(
        [cold],
        daily_budget_minutes=30,
        weights=PriorityWeights(w_forgetting_risk=0.50, w_overdue=0.10, w_importance=0.10, w_exam_proximity=0.10, w_historical_mistakes=0.10, w_expected_benefit=0.10),
        plan_date=today,
    )
    assert len(sched["daily_items"]) == 1
    assert "Not studied yet" in sched["daily_items"][0].why_now
    assert len(sched["daily_items"][0].evidence) >= 2
