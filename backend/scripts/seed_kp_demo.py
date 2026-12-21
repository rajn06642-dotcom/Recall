"""Seeds the KnowledgePulse demo student with realistic (student, topic, level) history."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from app.repository import (
    create_student,
    get_student_by_email,
    save_kp_attempt,
    set_challenge_completed,
    upsert_unit,
)
from app.services.auth import hash_password
from app.services.catalog import LEVEL_META, LEVEL_ORDER, UNLOCK_THRESHOLD
from app.services.retention import initial_stability_for_difficulty, recompute_topic_stability

DEMO_STUDENT_ID = "demo-student-01"
DEMO_STUDENT_NAME = "Aarav Patel"
DEMO_STUDENT_EMAIL = "demo@knowledgepulse.ai"
DEMO_STUDENT_PASS = "DemoPass123!"

# (topic_id, level, best_score, days_ago, events)
_DEMO_UNITS = [
    ("python-fundamentals", "beginner", 83.0, 3, [(-12, 70.0, 3), (-7, 80.0, 3), (-3, 83.0, 4)]),
    ("python-fundamentals", "intermediate", 50.0, 8, [(-18, 45.0, 2), (-12, 55.0, 2), (-8, 50.0, 2)]),
    ("python-fundamentals", "hard", None, None, []),
    ("pandas-analysis", "beginner", 50.0, 7, [(-16, 48.0, 2), (-11, 52.0, 2), (-7, 50.0, 2)]),
    ("pandas-analysis", "intermediate", None, None, []),
    ("pandas-analysis", "hard", None, None, []),
    ("ml-basics", "beginner", 83.0, 2, [(-14, 72.0, 3), (-8, 78.0, 3), (-2, 83.0, 4)]),
    ("ml-basics", "intermediate", 67.0, 5, [(-15, 60.0, 2), (-10, 64.0, 3), (-5, 67.0, 3)]),
    ("ml-basics", "hard", None, None, []),
    ("sql-applications", "beginner", 100.0, 1, [(-10, 85.0, 4), (-5, 92.0, 4), (-1, 100.0, 4)]),
    ("sql-applications", "intermediate", 67.0, 4, [(-13, 58.0, 2), (-9, 62.0, 3), (-4, 67.0, 3)]),
    ("sql-applications", "hard", None, None, []),
]


def seed_kp_demo_student(db_path: Path) -> str:
    existing = get_student_by_email(db_path, DEMO_STUDENT_EMAIL)
    if existing:
        return existing["id"]

    create_student(
        db_path,
        DEMO_STUDENT_ID,
        DEMO_STUDENT_NAME,
        DEMO_STUDENT_EMAIL,
        hash_password(DEMO_STUDENT_PASS),
    )

    today = date.today()
    unlocks: dict[str, dict[str, bool]] = {}
    for topic_id, level, best_score, days_ago, raw_events in _DEMO_UNITS:
        unlocks.setdefault(topic_id, {"beginner": True, "intermediate": False, "hard": False})
        diff = int(LEVEL_META[level]["difficulty"])
        if raw_events:
            dated_events = [
                (today + timedelta(days=offset), float(score), int(rating))
                for offset, score, rating in raw_events
            ]
            stability, _ = recompute_topic_stability(diff, dated_events)
            json_events = [[d.isoformat(), sc, rt] for d, sc, rt in dated_events]
            last_attempt = (today - timedelta(days=days_ago)).isoformat() if days_ago is not None else None
            # Store summary attempts so dashboard trend/counts come from real rows
            for idx, (ev_date, sc, _) in enumerate(dated_events[-1:]):
                save_kp_attempt(
                    db_path,
                    attempt_id=f"seed-att-{topic_id}-{level}",
                    student_id=DEMO_STUDENT_ID,
                    topic_id=topic_id,
                    level=level,
                    accuracy=sc,
                    correct_answers=round(sc / 100 * 6),
                    total_questions=6,
                    created_at_iso=f"{ev_date.isoformat()}T10:00:00Z",
                    payload={
                        "attempt_id": f"seed-att-{topic_id}-{level}",
                        "topic_id": topic_id,
                        "topic_name": topic_id,
                        "level": level,
                        "correct_answers": round(sc / 100 * 6),
                        "total_questions": 6,
                        "accuracy": int(round(sc)),
                        "hints_used_count": 0,
                        "review": [],
                        "prediction": {"risk": "medium", "probability": 0.4, "retention_estimate": 60},
                        "previous_prediction": {"risk": "medium", "probability": 0.5, "retention_estimate": 50},
                        "level_progress": int(round(sc)),
                        "unlock_threshold": UNLOCK_THRESHOLD,
                        "unlocked_levels": [],
                        "next_level_recommendation": {"recommended_level": level, "action": "repeat", "reason": "Seeded baseline."},
                        "real_world_highlights": [],
                    },
                )
        else:
            stability = initial_stability_for_difficulty(diff)
            json_events = []
            last_attempt = None

        lvl_idx = LEVEL_ORDER.index(level)
        if best_score is not None and best_score >= UNLOCK_THRESHOLD and lvl_idx + 1 < len(LEVEL_ORDER):
            unlocks[topic_id][LEVEL_ORDER[lvl_idx + 1]] = True

        upsert_unit(
            db_path,
            DEMO_STUDENT_ID,
            topic_id,
            level,
            best_score=best_score,
            last_attempt=last_attempt,
            stability_days=stability,
            review_count=len(json_events),
            unlocked=unlocks[topic_id][level],
            events=json_events,
        )

    set_challenge_completed(db_path, DEMO_STUDENT_ID, "python-fundamentals", "py-ch-b1", True)
    set_challenge_completed(db_path, DEMO_STUDENT_ID, "sql-applications", "sql-ch-b1", True)
    return DEMO_STUDENT_ID
