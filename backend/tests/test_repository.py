"""Portable repository contract tests.

Tests ONLY the 9 public functions in app.repository with opaque string IDs
and ISO date strings, so the exact same suite can be re-run unchanged after
swapping SQLite for MongoDB.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from app.repository import (
    add_topic,
    get_latest_revision_plan,
    get_progress_series,
    get_topic_risk_snapshots,
    list_topics,
    log_quiz_attempt,
    log_study,
    save_flagged_question,
    save_revision_plan,
)
from app.schemas import RevisionPlan


def test_topic_crud_uses_string_ids(tmp_path: Path) -> None:
    db_path = tmp_path / "repo.db"
    topic_id = add_topic(db_path, "ML", "Attention", difficulty=4)
    assert isinstance(topic_id, str)
    assert len(topic_id) > 0

    topics = list_topics(db_path)
    assert len(topics) == 1
    assert topics[0]["id"] == topic_id
    assert isinstance(topics[0]["created_at"], str)

    # Duplicate subject+title raises FileExistsError
    with pytest.raises(FileExistsError):
        add_topic(db_path, "ML", "Attention", difficulty=4)


def test_study_quiz_risk_and_iso_dates(tmp_path: Path) -> None:
    db_path = tmp_path / "repo.db"
    tid = add_topic(db_path, "DSA", "Graphs", difficulty=3)

    d_study = (date.today() - timedelta(days=6)).isoformat()
    d_quiz = date.today().isoformat()

    s1 = log_study(db_path, tid, d_study, activity_type="study", self_rating=2)
    s2 = log_quiz_attempt(db_path, tid, d_quiz, score_pct=92.0, total_questions=5)
    assert s2 > s1

    snaps = get_topic_risk_snapshots(db_path)
    assert len(snaps) == 1
    snap = snaps[0]
    assert snap.topic_id == tid
    assert isinstance(snap.last_revision_date, str)
    assert isinstance(snap.forgetting_window_date, str)
    assert snap.risk_tier == "Mastered"

    # Unknown opaque string ID raises LookupError
    with pytest.raises(LookupError):
        log_study(db_path, "nonexistent-id", d_quiz, "revision", 3)


def test_plan_flag_and_progress_round_trip(tmp_path: Path) -> None:
    db_path = tmp_path / "repo.db"
    tid = add_topic(db_path, "SQL", "Indexes", difficulty=3)
    log_quiz_attempt(db_path, tid, date.today().isoformat(), score_pct=80.0, total_questions=5)

    plan = RevisionPlan(
        plan_date=date.today().isoformat(),
        total_minutes=20,
        strategy_summary="Focus on indexing.",
        items=[
            {
                "topic_id": tid,
                "title": "Indexes",
                "risk_tier": "Mastered",
                "allocated_minutes": 20,
                "recommended_method": "Quick check",
                "why_now": "Recent review kept recall high.",
            }
        ],
    )
    plan_id = save_revision_plan(db_path, plan, 20, "gemini")
    assert isinstance(plan_id, str)

    loaded = get_latest_revision_plan(db_path)
    assert loaded is not None
    loaded_plan, source, budget, created_at = loaded
    assert loaded_plan.items[0].topic_id == tid
    assert source == "gemini"
    assert budget == 20
    assert isinstance(created_at, str)

    flag_id = save_flagged_question(
        db_path,
        topic_id=tid,
        stem="Which index type speeds up range queries?",
        options=["Hash", "B-Tree", "Bitmap", "None"],
        correct_index=1,
        explanation="B-Trees preserve sort order for ranges.",
        reason="Test flag",
    )
    assert isinstance(flag_id, str)

    ret_series, quiz_series, flags = get_progress_series(db_path, days=7)
    assert len(ret_series) >= 1 and isinstance(ret_series[0]["date"], str)
    assert len(quiz_series) >= 1 and isinstance(quiz_series[0]["date"], str)
    assert len(flags) == 1 and flags[0]["id"] == flag_id
