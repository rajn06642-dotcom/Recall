"""Seed the SQLite database with 15 realistic topics across 3 subjects.

Run from the project root:
    python -m scripts.seed_data
Safe to run repeatedly (skips existing topics unless --reset is passed).
Tuned so default retention calibration yields ~3 Critical, 3 At Risk,
5 Stable, and 4 Mastered topics.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

from app.config import load_settings
from app.repository import add_topic, list_topics, log_quiz_attempt, log_study

# (subject, title, difficulty, study_events, quiz_events)
# Event offsets are negative days relative to today so all 4 risk tiers appear.
SEED_TOPICS: list[
    tuple[
        str,
        str,
        int,
        list[tuple[int, str, int | None]],
        list[tuple[int, float]],
    ]
] = [
    # Subject 1: Machine Learning
    (
        "Machine Learning",
        "Gradient Descent & Learning Rates",
        4,
        [(-24, "study", 2), (-16, "revision", 2)],
        [(-14, 52.0)],
    ),  # Critical
    (
        "Machine Learning",
        "Bias-Variance Tradeoff",
        3,
        [(-19, "study", 3), (-9, "revision", 3)],
        [(-7, 74.0)],
    ),  # Stable
    (
        "Machine Learning",
        "Regularization (L1 vs L2)",
        4,
        [(-22, "study", 2), (-13, "revision", 2)],
        [(-12, 48.0)],
    ),  # Critical
    (
        "Machine Learning",
        "Cross-Validation Strategies",
        2,
        [(-18, "study", 3), (-6, "revision", 4)],
        [(-2, 92.0)],
    ),  # Mastered
    (
        "Machine Learning",
        "Precision, Recall & ROC-AUC",
        3,
        [(-20, "study", 3), (-11, "revision", 3)],
        [(-8, 82.0)],
    ),  # Stable
    # Subject 2: Data Structures & Algorithms
    (
        "Data Structures",
        "Binary Search Trees",
        3,
        [(-21, "study", 2), (-12, "revision", 2)],
        [(-9, 55.0)],
    ),  # At Risk
    (
        "Data Structures",
        "Hash Tables & Collisions",
        2,
        [(-21, "study", 3), (-13, "revision", 3)],
        [(-9, 86.0)],
    ),  # Stable
    (
        "Data Structures",
        "Dynamic Programming Basics",
        5,
        [(-20, "study", 1), (-11, "revision", 2)],
        [(-10, 40.0)],
    ),  # Critical
    (
        "Data Structures",
        "Graph Traversal (BFS vs DFS)",
        3,
        [(-14, "study", 3), (-4, "revision", 4)],
        [(-1, 90.0)],
    ),  # Mastered
    (
        "Data Structures",
        "Time & Space Complexity (Big-O)",
        2,
        [(-25, "study", 4), (-16, "revision", 4)],
        [(-11, 88.0)],
    ),  # Stable
    # Subject 3: Databases & SQL
    (
        "Databases & SQL",
        "SQL Joins & Subqueries",
        2,
        [(-16, "study", 3), (-7, "revision", 3)],
        [(-3, 84.0)],
    ),  # Mastered
    (
        "Databases & SQL",
        "Database Normalization (1NF-3NF)",
        3,
        [(-23, "study", 2), (-12, "revision", 2)],
        [(-8, 60.0)],
    ),  # At Risk
    (
        "Databases & SQL",
        "Indexing & Query Plans",
        4,
        [(-16, "study", 2)],
        [(-6, 58.0)],
    ),  # At Risk
    (
        "Databases & SQL",
        "ACID Transactions & Isolation",
        4,
        [(-15, "study", 3), (-6, "revision", 3)],
        [(-4, 72.0)],
    ),  # Stable
    (
        "Databases & SQL",
        "Window Functions in SQL",
        3,
        [(-12, "study", 3), (-2, "revision", 4)],
        [(-1, 94.0)],
    ),  # Mastered
]


def seed_database(db_path: Path, reset: bool = False) -> int:
    """Populate the database with sample topics and history."""
    if reset and db_path.exists():
        db_path.unlink()

    existing = {(str(t["subject"]), str(t["title"])) for t in list_topics(db_path)}
    today = date.today()
    inserted = 0

    for subject, title, difficulty, study_events, quiz_events in SEED_TOPICS:
        if (subject, title) in existing:
            continue
        topic_id = add_topic(db_path, subject, title, difficulty)
        for day_offset, activity_type, self_rating in study_events:
            log_study(
                db_path,
                topic_id,
                today + timedelta(days=day_offset),
                activity_type=activity_type,
                self_rating=self_rating,
            )
        for day_offset, score_pct in quiz_events:
            log_quiz_attempt(
                db_path,
                topic_id,
                today + timedelta(days=day_offset),
                score_pct=score_pct,
                total_questions=5,
            )
        inserted += 1

    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed sample learning data.")
    parser.add_argument("--reset", action="store_true", help="Delete existing DB first.")
    args = parser.parse_args()

    settings = load_settings()
    count = seed_database(settings.db_path, reset=args.reset)
    total = len(list_topics(settings.db_path))
    print(f"Seed complete: added {count} topics ({total} total) in {settings.db_path}")


if __name__ == "__main__":
    main()
