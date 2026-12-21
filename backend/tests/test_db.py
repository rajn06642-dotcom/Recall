"""Offline tests for the repository layer and seed script."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from app.repository import (
    add_topic,
    get_progress_series,
    get_topic_risk_snapshots,
    log_quiz_attempt,
    log_study,
    save_flagged_question,
)
from scripts.seed_data import seed_database


def test_add_log_quiz_and_retention_update(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    topic_id = add_topic(db_path, "CS", "Recursion", difficulty=3)
    s_study = log_study(db_path, topic_id, (date.today() - timedelta(days=5)).isoformat(), "study", 2)
    s_good_quiz = log_quiz_attempt(db_path, topic_id, date.today().isoformat(), score_pct=95.0)
    assert s_good_quiz > s_study

    snapshots = get_topic_risk_snapshots(db_path)
    assert len(snapshots) == 1
    assert snapshots[0].title == "Recursion"
    assert snapshots[0].risk_tier == "Mastered"
    assert snapshots[0].last_quiz_score_pct == 95.0


def test_seed_data_is_idempotent_and_covers_tiers(tmp_path: Path) -> None:
    db_path = tmp_path / "seed.db"
    first = seed_database(db_path)
    second = seed_database(db_path)
    assert first == 15
    assert second == 0

    snapshots = get_topic_risk_snapshots(db_path)
    tiers = {s.risk_tier for s in snapshots}
    assert {"Critical", "At Risk", "Mastered"}.issubset(tiers)


def test_flag_question_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "flags.db"
    topic_id = add_topic(db_path, "SQL", "Joins", difficulty=2)

    save_flagged_question(
        db_path,
        topic_id=topic_id,
        stem="Which join returns unmatched rows from both tables?",
        options=["INNER", "LEFT", "FULL OUTER", "CROSS"],
        correct_index=2,
        explanation="FULL OUTER JOIN keeps unmatched rows from both sides.",
        reason="Ambiguous wording",
    )
    _, _, flags = get_progress_series(db_path)
    assert len(flags) == 1
    assert flags[0]["reason"] == "Ambiguous wording"
