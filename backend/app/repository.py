"""Repository boundary exposing ONLY the 9 agreed storage functions.

No route, planner, quiz, retention, or ML module imports sqlite3 or writes SQL.
To migrate to MongoDB later, replace the private SQLite helpers inside this
module while keeping the exact same 9 function signatures, opaque string IDs,
and ISO-8601 date strings.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

from app import mongo_store
from app.schemas import RevisionPlan, TopicRiskSnapshot
from app.services.retention import (
    DEFAULT_PARAMS,
    RISK_PRIORITY,
    RetentionParams,
    classify_risk,
    compute_forgetting_window,
    compute_retention,
    initial_stability_for_difficulty,
    recompute_topic_stability,
)

__all__ = [
    "add_topic",
    "list_topics",
    "log_study",
    "log_quiz_attempt",
    "get_topic_risk_snapshots",
    "save_revision_plan",
    "get_latest_revision_plan",
    "save_flagged_question",
    "get_progress_series",
]


@contextmanager
def _connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        INSERT OR IGNORE INTO schema_migrations (version) VALUES ('v1_core_tables');
        INSERT OR IGNORE INTO schema_migrations (version) VALUES ('v2_kp_multi_student');
        INSERT OR IGNORE INTO schema_migrations (version) VALUES ('v3_learner_profiles_and_topic_states');
        INSERT OR IGNORE INTO schema_migrations (version) VALUES ('v4_security_and_indexes');
        INSERT OR IGNORE INTO schema_migrations (version) VALUES ('v5_model_monitoring_and_consent');
        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            title TEXT NOT NULL,
            difficulty INTEGER NOT NULL CHECK(difficulty BETWEEN 1 AND 5),
            stability_days REAL NOT NULL CHECK(stability_days > 0),
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(subject, title)
        );
        CREATE TABLE IF NOT EXISTS study_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            activity_type TEXT NOT NULL CHECK(activity_type IN ('study', 'revision', 'quiz')),
            self_rating INTEGER CHECK(self_rating IS NULL OR self_rating BETWEEN 1 AND 4),
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS quiz_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            score_pct REAL NOT NULL CHECK(score_pct BETWEEN 0 AND 100),
            total_questions INTEGER NOT NULL DEFAULT 5 CHECK(total_questions > 0),
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS revision_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_date TEXT NOT NULL,
            daily_budget_minutes INTEGER NOT NULL,
            source TEXT NOT NULL,
            plan_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS flagged_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL,
            stem TEXT NOT NULL,
            options_json TEXT NOT NULL,
            correct_index INTEGER NOT NULL CHECK(correct_index BETWEEN 0 AND 3),
            explanation TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT 'Reported by learner',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        );
        -- KnowledgePulse multi-student tables keyed by (student_id, topic_id, level)
        CREATE TABLE IF NOT EXISTS students (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS kp_units (
            student_id TEXT NOT NULL,
            topic_id TEXT NOT NULL,
            level TEXT NOT NULL,
            best_score REAL,
            last_attempt TEXT,
            stability_days REAL NOT NULL DEFAULT 8.0,
            review_count INTEGER NOT NULL DEFAULT 0,
            unlocked INTEGER NOT NULL DEFAULT 0,
            events_json TEXT NOT NULL DEFAULT '[]',
            PRIMARY KEY (student_id, topic_id, level),
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS kp_attempts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            topic_id TEXT NOT NULL,
            level TEXT NOT NULL,
            accuracy REAL NOT NULL,
            correct_answers INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS kp_generated_quizzes (
            quiz_id TEXT PRIMARY KEY,
            student_id TEXT,
            topic_id TEXT NOT NULL,
            level TEXT NOT NULL,
            source TEXT NOT NULL,
            verified INTEGER NOT NULL DEFAULT 0,
            questions_json TEXT NOT NULL,
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS kp_plan_items (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            topic_id TEXT NOT NULL,
            topic_name TEXT NOT NULL,
            level TEXT NOT NULL,
            due_date TEXT NOT NULL,
            minutes INTEGER NOT NULL,
            priority TEXT NOT NULL,
            risk TEXT NOT NULL,
            why_now TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT 'fallback',
            completed INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS kp_completed_challenges (
            student_id TEXT NOT NULL,
            topic_id TEXT NOT NULL,
            challenge_id TEXT NOT NULL,
            PRIMARY KEY (student_id, topic_id, challenge_id),
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS kp_recommendations (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            topic_id TEXT NOT NULL,
            level TEXT NOT NULL,
            created_at TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS kp_learning_sessions (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            topic_id TEXT NOT NULL,
            level TEXT NOT NULL,
            session_type TEXT NOT NULL,
            duration_minutes INTEGER NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            timestamp TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS kp_feedback (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            item_type TEXT NOT NULL,
            item_id TEXT NOT NULL,
            rating TEXT NOT NULL,
            flag_reason TEXT NOT NULL DEFAULT '',
            comment TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS learner_profiles (
            student_id TEXT PRIMARY KEY,
            profile_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS topic_memory_states (
            student_id TEXT NOT NULL,
            topic_id TEXT NOT NULL,
            level TEXT NOT NULL,
            state_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (student_id, topic_id, level),
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_kp_attempts_student_date ON kp_attempts(student_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_kp_plan_student_comp ON kp_plan_items(student_id, completed);
        CREATE INDEX IF NOT EXISTS idx_kp_sessions_student ON kp_learning_sessions(student_id);
        CREATE INDEX IF NOT EXISTS idx_kp_recs_student ON kp_recommendations(student_id);
        CREATE TABLE IF NOT EXISTS learner_consent (
            student_id TEXT PRIMARY KEY,
            consent_granted INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS prediction_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            learner_pseudonym TEXT NOT NULL,
            topic_id TEXT NOT NULL,
            level TEXT NOT NULL,
            prediction_timestamp TEXT NOT NULL,
            scheduled_horizon_days REAL NOT NULL,
            model_version TEXT NOT NULL,
            feature_snapshot_json TEXT NOT NULL,
            formula_prediction REAL NOT NULL,
            ml_prediction REAL,
            final_prediction REAL NOT NULL,
            relevant_review_events_json TEXT NOT NULL,
            data_source TEXT NOT NULL DEFAULT 'real_consented',
            attempt_kind TEXT,
            actual_outcome INTEGER,
            actual_score_pct REAL,
            assessment_timestamp TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_pred_logs_pseudo_topic ON prediction_logs(learner_pseudonym, topic_id, level, assessment_timestamp);
        CREATE INDEX IF NOT EXISTS idx_pred_logs_source_status ON prediction_logs(data_source, actual_outcome);
        """
    )
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _parse_db_id(topic_id: str) -> int:
    try:
        return int(topic_id)
    except (TypeError, ValueError) as exc:
        raise LookupError(f"Topic '{topic_id}' not found.") from exc


def _to_iso_date(value: date | str) -> str:
    return value if isinstance(value, str) else value.isoformat()


def _fetch_events(
    conn: sqlite3.Connection, db_topic_id: int
) -> tuple[list[tuple[date, float | None, int | None]], list[dict[str, object]]]:
    events: list[tuple[date, float | None, int | None]] = []
    history: list[dict[str, object]] = []

    for row in conn.execute(
        "SELECT date, activity_type, self_rating FROM study_logs "
        "WHERE topic_id = ? ORDER BY date ASC, id ASC",
        (db_topic_id,),
    ):
        if row["activity_type"] != "quiz":
            d = date.fromisoformat(row["date"])
            events.append((d, None, row["self_rating"]))
            history.append(
                {
                    "date": d.isoformat(),
                    "type": str(row["activity_type"]).title(),
                    "detail": f"Self-rating: {row['self_rating']}/4"
                    if row["self_rating"] is not None
                    else "Completed",
                    "score_pct": None,
                }
            )

    for row in conn.execute(
        "SELECT date, score_pct, total_questions FROM quiz_attempts "
        "WHERE topic_id = ? ORDER BY date ASC, id ASC",
        (db_topic_id,),
    ):
        d = date.fromisoformat(row["date"])
        events.append((d, float(row["score_pct"]), None))
        history.append(
            {
                "date": d.isoformat(),
                "type": "Quiz",
                "detail": f"Score: {row['score_pct']:.0f}% ({row['total_questions']} Qs)",
                "score_pct": float(row["score_pct"]),
            }
        )

    events.sort(key=lambda item: item[0])
    history.sort(key=lambda item: str(item["date"]))
    return events, history


def _recompute_stability(
    conn: sqlite3.Connection,
    db_topic_id: int,
    params: RetentionParams,
) -> float:
    row = conn.execute("SELECT difficulty FROM topics WHERE id = ?", (db_topic_id,)).fetchone()
    if not row:
        raise LookupError(f"Topic '{db_topic_id}' not found.")
    events, _ = _fetch_events(conn, db_topic_id)
    new_s, _ = recompute_topic_stability(int(row["difficulty"]), events, params)
    conn.execute("UPDATE topics SET stability_days = ? WHERE id = ?", (new_s, db_topic_id))
    return new_s


# ---------------------------------------------------------------------------
# Public Repository Contract (ONLY these 9 functions)
# ---------------------------------------------------------------------------


def add_topic(
    db_path: Path,
    subject: str,
    title: str,
    difficulty: int,
    params: RetentionParams = DEFAULT_PARAMS,
) -> str:
    """Create a topic and return its opaque string ID."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.add_topic(subject, title, difficulty, params)
    clean_subject = subject.strip()
    clean_title = title.strip()
    if not clean_subject or not clean_title:
        raise ValueError("Subject and title are required.")
    if not (1 <= difficulty <= 5):
        raise ValueError("Difficulty must be between 1 and 5.")

    s0 = initial_stability_for_difficulty(difficulty, params)
    with _connect(db_path) as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO topics (subject, title, difficulty, stability_days) VALUES (?, ?, ?, ?)",
                (clean_subject, clean_title, difficulty, s0),
            )
        except sqlite3.IntegrityError as exc:
            raise FileExistsError(
                f"Topic '{clean_title}' in '{clean_subject}' already exists."
            ) from exc
        return str(cursor.lastrowid)


def list_topics(db_path: Path) -> list[dict[str, object]]:
    """Return all topics with string IDs and ISO timestamps."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.list_topics()
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, subject, title, difficulty, stability_days, created_at "
            "FROM topics ORDER BY subject, title"
        ).fetchall()
    return [
        {
            "id": str(row["id"]),
            "subject": str(row["subject"]),
            "title": str(row["title"]),
            "difficulty": int(row["difficulty"]),
            "stability_days": float(row["stability_days"]),
            "created_at": str(row["created_at"]),
        }
        for row in rows
    ]


def log_study(
    db_path: Path,
    topic_id: str,
    log_date: date | str,
    activity_type: str = "revision",
    self_rating: int | None = None,
    params: RetentionParams = DEFAULT_PARAMS,
) -> float:
    """Persist a study/revision log and return updated stability S."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.log_study(topic_id, log_date, activity_type, self_rating, params)
    if activity_type not in ("study", "revision", "quiz"):
        raise ValueError("activity_type must be study, revision, or quiz.")
    if self_rating is not None and not (1 <= self_rating <= 4):
        raise ValueError("self_rating must be between 1 and 4.")

    db_id = _parse_db_id(topic_id)
    iso = _to_iso_date(log_date)
    with _connect(db_path) as conn:
        exists = conn.execute("SELECT 1 FROM topics WHERE id = ?", (db_id,)).fetchone()
        if not exists:
            raise LookupError(f"Topic '{topic_id}' not found.")
        conn.execute(
            "INSERT INTO study_logs (topic_id, date, activity_type, self_rating) VALUES (?, ?, ?, ?)",
            (db_id, iso, activity_type, self_rating),
        )
        return _recompute_stability(conn, db_id, params)


def log_quiz_attempt(
    db_path: Path,
    topic_id: str,
    attempt_date: date | str,
    score_pct: float,
    total_questions: int = 5,
    params: RetentionParams = DEFAULT_PARAMS,
) -> float:
    """Persist a quiz attempt and return updated stability S."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.log_quiz_attempt(topic_id, attempt_date, score_pct, total_questions, params)
    if not (0.0 <= score_pct <= 100.0):
        raise ValueError("score_pct must be between 0 and 100.")

    db_id = _parse_db_id(topic_id)
    iso = _to_iso_date(attempt_date)
    with _connect(db_path) as conn:
        exists = conn.execute("SELECT 1 FROM topics WHERE id = ?", (db_id,)).fetchone()
        if not exists:
            raise LookupError(f"Topic '{topic_id}' not found.")
        conn.execute(
            "INSERT INTO quiz_attempts (topic_id, date, score_pct, total_questions) VALUES (?, ?, ?, ?)",
            (db_id, iso, float(score_pct), int(total_questions)),
        )
        conn.execute(
            "INSERT INTO study_logs (topic_id, date, activity_type, self_rating) VALUES (?, ?, 'quiz', NULL)",
            (db_id, iso),
        )
        return _recompute_stability(conn, db_id, params)


def get_topic_risk_snapshots(
    db_path: Path,
    as_of: date | None = None,
    params: RetentionParams = DEFAULT_PARAMS,
) -> list[TopicRiskSnapshot]:
    """Return retention risk snapshots with string IDs and ISO date strings."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_topic_risk_snapshots(as_of=as_of, params=params)
    today = as_of or date.today()
    snapshots: list[TopicRiskSnapshot] = []

    with _connect(db_path) as conn:
        topic_rows = conn.execute(
            "SELECT id, subject, title, difficulty FROM topics"
        ).fetchall()
        for topic in topic_rows:
            db_id = int(topic["id"])
            difficulty = int(topic["difficulty"])
            events, history = _fetch_events(conn, db_id)
            stability, last_date = recompute_topic_stability(difficulty, events, params)

            quiz_row = conn.execute(
                "SELECT score_pct FROM quiz_attempts WHERE topic_id = ? "
                "ORDER BY date DESC, id DESC LIMIT 1",
                (db_id,),
            ).fetchone()
            last_score = float(quiz_row["score_pct"]) if quiz_row else None

            if last_date is None:
                days_elapsed = 0.0
                retention = 0.0
                window_date = today
            else:
                days_elapsed = max(0.0, float((today - last_date).days))
                retention = compute_retention(days_elapsed, stability)
                window_date = compute_forgetting_window(
                    last_date, stability, threshold=params.target_threshold
                )

            snapshots.append(
                TopicRiskSnapshot(
                    topic_id=str(db_id),
                    subject=str(topic["subject"]),
                    title=str(topic["title"]),
                    difficulty=difficulty,
                    last_revision_date=last_date.isoformat() if last_date else None,
                    days_since_revision=days_elapsed,
                    stability_days=stability,
                    retention=round(retention, 4),
                    risk_tier=classify_risk(retention),
                    forgetting_window_date=window_date.isoformat(),
                    last_quiz_score_pct=last_score,
                    review_count=len(events),
                    events=[(d.isoformat(), sc, rt) for d, sc, rt in events],
                    history=history,
                )
            )

    snapshots.sort(key=lambda s: (RISK_PRIORITY[s.risk_tier], s.retention, s.forgetting_window_date))
    return snapshots


def save_revision_plan(
    db_path: Path,
    plan: RevisionPlan,
    daily_budget_minutes: int,
    source: str,
) -> str:
    """Persist a generated revision plan and return its string ID."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.save_revision_plan(plan, daily_budget_minutes, source)
    with _connect(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO revision_plans (plan_date, daily_budget_minutes, source, plan_json) "
            "VALUES (?, ?, ?, ?)",
            (plan.plan_date, int(daily_budget_minutes), source, plan.model_dump_json()),
        )
        return str(cursor.lastrowid)


def get_latest_revision_plan(db_path: Path) -> tuple[RevisionPlan, str, int, str] | None:
    """Return the most recently saved revision plan, or None if none exist."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_latest_revision_plan()
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT plan_json, source, daily_budget_minutes, created_at "
            "FROM revision_plans ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if not row:
        return None
    plan = RevisionPlan.model_validate_json(row["plan_json"])
    return plan, str(row["source"]), int(row["daily_budget_minutes"]), str(row["created_at"])


def save_flagged_question(
    db_path: Path,
    topic_id: str,
    stem: str,
    options: list[str],
    correct_index: int,
    explanation: str,
    reason: str = "Reported by learner",
) -> str:
    """Persist a learner-flagged AI question and return its string ID."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.save_flagged_question(topic_id, stem, options, correct_index, explanation, reason)
    db_id = _parse_db_id(topic_id)
    with _connect(db_path) as conn:
        exists = conn.execute("SELECT 1 FROM topics WHERE id = ?", (db_id,)).fetchone()
        if not exists:
            raise LookupError(f"Topic '{topic_id}' not found.")
        cursor = conn.execute(
            "INSERT INTO flagged_questions "
            "(topic_id, stem, options_json, correct_index, explanation, reason) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                db_id,
                stem,
                json.dumps(options),
                int(correct_index),
                explanation,
                reason.strip() or "Reported by learner",
            ),
        )
        return str(cursor.lastrowid)


def get_progress_series(
    db_path: Path,
    days: int = 30,
    as_of: date | None = None,
    params: RetentionParams = DEFAULT_PARAMS,
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    """Return (retention_series, quiz_series, flagged_questions) with ISO date strings."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_progress_series(days=days, as_of=as_of, params=params)
    today = as_of or date.today()
    start = today - timedelta(days=days - 1)
    retention_series: list[dict[str, object]] = []
    quiz_series: list[dict[str, object]] = []

    with _connect(db_path) as conn:
        topic_rows = conn.execute("SELECT id, difficulty FROM topics").fetchall()
        events_by_topic = {
            int(t["id"]): (int(t["difficulty"]), _fetch_events(conn, int(t["id"]))[0])
            for t in topic_rows
        }

        for i in range(days):
            d = start + timedelta(days=i)
            values: list[float] = []
            for difficulty, events in events_by_topic.values():
                up_to_d = [e for e in events if e[0] <= d]
                if not up_to_d:
                    continue
                stability, last_d = recompute_topic_stability(difficulty, up_to_d, params)
                if last_d is not None:
                    values.append(compute_retention((d - last_d).days, stability))
            if values:
                retention_series.append(
                    {"date": d.isoformat(), "avg_retention": round(sum(values) / len(values), 4)}
                )

        quiz_rows = conn.execute(
            "SELECT date, AVG(score_pct) AS avg_score, COUNT(*) AS attempts "
            "FROM quiz_attempts WHERE date >= ? AND date <= ? "
            "GROUP BY date ORDER BY date ASC",
            (start.isoformat(), today.isoformat()),
        ).fetchall()
        for row in quiz_rows:
            quiz_series.append(
                {
                    "date": str(row["date"]),
                    "avg_score_pct": round(float(row["avg_score"]), 1),
                    "attempts": int(row["attempts"]),
                }
            )

        flag_rows = conn.execute(
            "SELECT f.id, t.title AS topic_title, f.stem, f.reason, f.created_at "
            "FROM flagged_questions f JOIN topics t ON t.id = f.topic_id "
            "ORDER BY f.id DESC"
        ).fetchall()
        flagged = [
            {
                "id": str(row["id"]),
                "topic_title": str(row["topic_title"]),
                "stem": str(row["stem"]),
                "reason": str(row["reason"]),
                "created_at": str(row["created_at"]),
            }
            for row in flag_rows
        ]

    return retention_series, quiz_series, flagged


# ---------------------------------------------------------------------------
# KnowledgePulse Multi-Student Compatibility Helpers (SQLite adapter)
# ---------------------------------------------------------------------------


def create_student(
    db_path: Path, student_id: str, name: str, email: str, password_hash: str
) -> dict[str, str]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.create_student(student_id, name, email, password_hash)
    clean_email = email.strip().lower()
    with _connect(db_path) as conn:
        try:
            conn.execute(
                "INSERT INTO students (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
                (student_id, name.strip(), clean_email, password_hash),
            )
        except sqlite3.IntegrityError as exc:
            raise FileExistsError(f"Email '{clean_email}' is already registered.") from exc
    return {"id": student_id, "name": name.strip(), "email": clean_email}


def get_student_by_email(db_path: Path, email: str) -> dict[str, str] | None:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_student_by_email(email)
    clean_email = email.strip().lower()
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash FROM students WHERE email = ?",
            (clean_email,),
        ).fetchone()
    return dict(row) if row else None


def get_student_by_id(db_path: Path, student_id: str) -> dict[str, str] | None:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_student_by_id(student_id)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()
    return dict(row) if row else None


def upsert_unit(
    db_path: Path,
    student_id: str,
    topic_id: str,
    level: str,
    *,
    best_score: float | None,
    last_attempt: str | None,
    stability_days: float,
    review_count: int,
    unlocked: bool,
    events: list[list[object]],
) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.upsert_unit(
            student_id,
            topic_id,
            level,
            best_score=best_score,
            last_attempt=last_attempt,
            stability_days=stability_days,
            review_count=review_count,
            unlocked=unlocked,
            events=events,
        )
        return
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO kp_units
                (student_id, topic_id, level, best_score, last_attempt, stability_days, review_count, unlocked, events_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id, topic_id, level) DO UPDATE SET
                best_score=excluded.best_score,
                last_attempt=excluded.last_attempt,
                stability_days=excluded.stability_days,
                review_count=excluded.review_count,
                unlocked=excluded.unlocked,
                events_json=excluded.events_json
            """,
            (
                student_id,
                topic_id,
                level,
                best_score,
                last_attempt,
                float(stability_days),
                int(review_count),
                1 if unlocked else 0,
                json.dumps(events),
            ),
        )


def get_student_unit(
    db_path: Path, student_id: str, topic_id: str, level: str
) -> dict[str, object] | None:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_student_unit(student_id, topic_id, level)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM kp_units WHERE student_id = ? AND topic_id = ? AND level = ?",
            (student_id, topic_id, level),
        ).fetchone()
    if not row:
        return None
    return {
        "student_id": str(row["student_id"]),
        "topic_id": str(row["topic_id"]),
        "level": str(row["level"]),
        "best_score": float(row["best_score"]) if row["best_score"] is not None else None,
        "last_attempt": str(row["last_attempt"]) if row["last_attempt"] else None,
        "stability_days": float(row["stability_days"]),
        "review_count": int(row["review_count"]),
        "unlocked": bool(row["unlocked"]),
        "events": json.loads(row["events_json"] or "[]"),
    }


def list_student_units(db_path: Path, student_id: str) -> list[dict[str, object]]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.list_student_units(student_id)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM kp_units WHERE student_id = ?", (student_id,)
        ).fetchall()
    return [
        {
            "student_id": str(row["student_id"]),
            "topic_id": str(row["topic_id"]),
            "level": str(row["level"]),
            "best_score": float(row["best_score"]) if row["best_score"] is not None else None,
            "last_attempt": str(row["last_attempt"]) if row["last_attempt"] else None,
            "stability_days": float(row["stability_days"]),
            "review_count": int(row["review_count"]),
            "unlocked": bool(row["unlocked"]),
            "events": json.loads(row["events_json"] or "[]"),
        }
        for row in rows
    ]


def save_kp_attempt(
    db_path: Path,
    attempt_id: str,
    student_id: str,
    topic_id: str,
    level: str,
    accuracy: float,
    correct_answers: int,
    total_questions: int,
    created_at_iso: str,
    payload: dict[str, object],
) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.save_kp_attempt(
            attempt_id,
            student_id,
            topic_id,
            level,
            accuracy,
            correct_answers,
            total_questions,
            created_at_iso,
            payload,
        )
        return
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO kp_attempts "
            "(id, student_id, topic_id, level, accuracy, correct_answers, total_questions, created_at, payload_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                attempt_id,
                student_id,
                topic_id,
                level,
                float(accuracy),
                int(correct_answers),
                int(total_questions),
                created_at_iso,
                json.dumps(payload),
            ),
        )


def get_kp_attempt(db_path: Path, attempt_id: str) -> tuple[str, dict[str, object]] | None:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_kp_attempt(attempt_id)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT student_id, payload_json FROM kp_attempts WHERE id = ?", (attempt_id,)
        ).fetchone()
    if not row:
        return None
    return str(row["student_id"]), json.loads(row["payload_json"])


def list_kp_attempts(db_path: Path, student_id: str) -> list[dict[str, object]]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.list_kp_attempts(student_id)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, topic_id, level, accuracy, correct_answers, total_questions, created_at, payload_json "
            "FROM kp_attempts WHERE student_id = ? ORDER BY created_at ASC",
            (student_id,),
        ).fetchall()
    out: list[dict[str, object]] = []
    for row in rows:
        item = dict(row)
        raw_payload = item.pop("payload_json", None)
        try:
            item["payload"] = json.loads(raw_payload) if raw_payload else {}
        except Exception:
            item["payload"] = {}
        out.append(item)
    return out


def store_generated_quiz(
    db_path: Path,
    quiz_id: str,
    student_id: str | None,
    topic_id: str,
    level: str,
    source: str,
    verified: bool,
    questions: list[dict[str, object]],
    expires_at_iso: str,
) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.store_generated_quiz(
            quiz_id, student_id, topic_id, level, source, verified, questions, expires_at_iso
        )
        return
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO kp_generated_quizzes "
            "(quiz_id, student_id, topic_id, level, source, verified, questions_json, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                quiz_id,
                student_id,
                topic_id,
                level,
                source,
                1 if verified else 0,
                json.dumps(questions),
                expires_at_iso,
            ),
        )


def list_recent_quiz_stems(
    db_path: Path, topic_id: str, level: str, limit: int = 20
) -> list[str]:
    """Return recent generated question stems for (topic_id, level) across students."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.list_recent_quiz_stems(topic_id, level, limit=limit)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT questions_json FROM kp_generated_quizzes "
            "WHERE topic_id = ? AND level = ? ORDER BY rowid DESC LIMIT 6",
            (topic_id, level),
        ).fetchall()
    stems: list[str] = []
    seen: set[str] = set()
    for row in rows:
        try:
            items = json.loads(row["questions_json"])
        except Exception:
            continue
        for item in items:
            prompt = str(item.get("prompt") or item.get("stem") or "").strip()
            if prompt and prompt not in seen:
                seen.add(prompt)
                stems.append(prompt)
                if len(stems) >= limit:
                    return stems
    return stems


def get_generated_quiz(db_path: Path, quiz_id: str) -> dict[str, object] | None:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_generated_quiz(quiz_id)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM kp_generated_quizzes WHERE quiz_id = ?", (quiz_id,)
        ).fetchone()
    if not row:
        return None
    return {
        "quiz_id": str(row["quiz_id"]),
        "student_id": row["student_id"],
        "topic_id": str(row["topic_id"]),
        "level": str(row["level"]),
        "source": str(row["source"]),
        "verified": bool(row["verified"]),
        "questions": json.loads(row["questions_json"]),
        "expires_at": str(row["expires_at"]),
    }


def save_kp_plan_items(
    db_path: Path, student_id: str, items: list[dict[str, object]]
) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.save_kp_plan_items(student_id, items)
        return
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM kp_plan_items WHERE student_id = ?", (student_id,))
        for item in items:
            conn.execute(
                "INSERT INTO kp_plan_items "
                "(id, student_id, topic_id, topic_name, level, due_date, minutes, priority, risk, why_now, source, completed) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    str(item["id"]),
                    student_id,
                    str(item["topic_id"]),
                    str(item["topic_name"]),
                    str(item["level"]),
                    str(item["due_date"]),
                    int(item["minutes"]),
                    str(item["priority"]),
                    str(item["risk"]),
                    str(item.get("why_now", "")),
                    str(item.get("source", "fallback")),
                    0,
                ),
            )


def get_kp_plan_items(db_path: Path, student_id: str) -> list[dict[str, object]]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_kp_plan_items(student_id)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, topic_id, topic_name, level, due_date, minutes, priority, risk, why_now, source "
            "FROM kp_plan_items WHERE student_id = ? AND completed = 0 ORDER BY due_date ASC",
            (student_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def complete_kp_plan_item(db_path: Path, student_id: str, item_id: str) -> dict[str, object] | None:
    if mongo_store.is_mongo_enabled():
        return mongo_store.complete_kp_plan_item(student_id, item_id)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, topic_id, topic_name, level, minutes FROM kp_plan_items "
            "WHERE id = ? AND student_id = ?",
            (item_id, student_id),
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE kp_plan_items SET completed = 1 WHERE id = ? AND student_id = ?",
            (item_id, student_id),
        )
        return dict(row)


def set_challenge_completed(
    db_path: Path, student_id: str, topic_id: str, challenge_id: str, completed: bool
) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.set_challenge_completed(student_id, topic_id, challenge_id, completed)
        return
    with _connect(db_path) as conn:
        if completed:
            conn.execute(
                "INSERT OR IGNORE INTO kp_completed_challenges (student_id, topic_id, challenge_id) "
                "VALUES (?, ?, ?)",
                (student_id, topic_id, challenge_id),
            )
        else:
            conn.execute(
                "DELETE FROM kp_completed_challenges "
                "WHERE student_id = ? AND topic_id = ? AND challenge_id = ?",
                (student_id, topic_id, challenge_id),
            )


def get_completed_challenges(db_path: Path, student_id: str, topic_id: str) -> set[str]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_completed_challenges(student_id, topic_id)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT challenge_id FROM kp_completed_challenges WHERE student_id = ? AND topic_id = ?",
            (student_id, topic_id),
        ).fetchall()
    return {str(r["challenge_id"]) for r in rows}


def save_kp_recommendation(
    db_path: Path,
    rec_id: str,
    student_id: str,
    topic_id: str,
    level: str,
    created_at_iso: str,
    payload: dict[str, object],
) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.save_kp_recommendation(rec_id, student_id, topic_id, level, created_at_iso, payload)
        return
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO kp_recommendations (id, student_id, topic_id, level, created_at, payload_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (rec_id, student_id, topic_id, level, created_at_iso, json.dumps(payload)),
        )


def list_kp_recommendations(
    db_path: Path, student_id: str, limit: int = 12
) -> list[dict[str, object]]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.list_kp_recommendations(student_id, limit=limit)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT payload_json FROM kp_recommendations WHERE student_id = ? "
            "ORDER BY rowid DESC LIMIT ?",
            (student_id, limit),
        ).fetchall()
    return [json.loads(r["payload_json"]) for r in rows]


def save_learning_session(
    db_path: Path,
    session_id: str,
    student_id: str,
    topic_id: str,
    level: str,
    session_type: str,
    duration_minutes: int,
    notes: str,
    timestamp_iso: str,
) -> dict[str, object]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.save_learning_session(
            session_id, student_id, topic_id, level, session_type, duration_minutes, notes, timestamp_iso
        )
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO kp_learning_sessions "
            "(id, student_id, topic_id, level, session_type, duration_minutes, notes, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (session_id, student_id, topic_id, level, session_type, duration_minutes, notes, timestamp_iso),
        )
    return {
        "id": session_id,
        "student_id": student_id,
        "topic_id": topic_id,
        "level": level,
        "session_type": session_type,
        "duration_minutes": duration_minutes,
        "notes": notes,
        "timestamp": timestamp_iso,
    }


def list_learning_sessions(
    db_path: Path, student_id: str, limit: int = 50
) -> list[dict[str, object]]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.list_learning_sessions(student_id, limit=limit)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, student_id, topic_id, level, session_type, duration_minutes, notes, timestamp "
            "FROM kp_learning_sessions WHERE student_id = ? ORDER BY rowid DESC LIMIT ?",
            (student_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def save_kp_feedback(
    db_path: Path,
    fb_id: str,
    student_id: str,
    item_type: str,
    item_id: str,
    rating: str,
    flag_reason: str,
    comment: str,
    created_at_iso: str,
) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.save_kp_feedback(
            fb_id, student_id, item_type, item_id, rating, flag_reason, comment, created_at_iso
        )
        return
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO kp_feedback (id, student_id, item_type, item_id, rating, flag_reason, comment, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (fb_id, student_id, item_type, item_id, rating, flag_reason, comment, created_at_iso),
        )


def delete_student_account(db_path: Path, student_id: str) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.delete_student_account(student_id)
        return
    with _connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))


def save_learner_profile(db_path: Path, student_id: str, profile: dict[str, object], updated_at_iso: str) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.save_learner_profile(student_id, profile, updated_at_iso)
        return
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO learner_profiles (student_id, profile_json, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(student_id) DO UPDATE SET profile_json=excluded.profile_json, updated_at=excluded.updated_at",
            (student_id, json.dumps(profile), updated_at_iso),
        )


def get_learner_profile(db_path: Path, student_id: str) -> dict[str, object] | None:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_learner_profile(student_id)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT profile_json FROM learner_profiles WHERE student_id = ?", (student_id,)
        ).fetchone()
    return json.loads(row["profile_json"]) if row else None


def save_topic_memory_state(
    db_path: Path,
    student_id: str,
    topic_id: str,
    level: str,
    state_data: dict[str, object],
    updated_at_iso: str,
) -> None:
    if mongo_store.is_mongo_enabled():
        mongo_store.save_topic_memory_state(student_id, topic_id, level, state_data, updated_at_iso)
        return
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO topic_memory_states (student_id, topic_id, level, state_json, updated_at) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(student_id, topic_id, level) DO UPDATE SET "
            "state_json=excluded.state_json, updated_at=excluded.updated_at",
            (student_id, topic_id, level, json.dumps(state_data), updated_at_iso),
        )


def get_topic_memory_state(
    db_path: Path, student_id: str, topic_id: str, level: str
) -> dict[str, object] | None:
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_topic_memory_state(student_id, topic_id, level)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT state_json FROM topic_memory_states WHERE student_id = ? AND topic_id = ? AND level = ?",
            (student_id, topic_id, level),
        ).fetchone()
    return json.loads(row["state_json"]) if row else None


def list_topic_memory_states(db_path: Path, student_id: str) -> list[dict[str, object]]:
    if mongo_store.is_mongo_enabled():
        return mongo_store.list_topic_memory_states(student_id)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT state_json FROM topic_memory_states WHERE student_id = ?", (student_id,)
        ).fetchall()
    return [json.loads(r["state_json"]) for r in rows]


def get_plan_completion_stats(db_path: Path, student_id: str) -> tuple[int, int]:
    """Return (completed_count, total_count) for student's revision plan items."""
    if mongo_store.is_mongo_enabled():
        return mongo_store.get_plan_completion_stats(student_id)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END) AS done, COUNT(*) AS total "
            "FROM kp_plan_items WHERE student_id = ?",
            (student_id,),
        ).fetchone()
    if not row or not row["total"]:
        return 0, 0
    return int(row["done"] or 0), int(row["total"])


def set_learner_consent(
    db_path: Path,
    student_id: str,
    consent_granted: bool,
    updated_at_iso: str,
) -> dict[str, object]:
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO learner_consent (student_id, consent_granted, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(student_id) DO UPDATE SET consent_granted=excluded.consent_granted, updated_at=excluded.updated_at",
            (student_id, 1 if consent_granted else 0, updated_at_iso),
        )
    return {"student_id": student_id, "consent_granted": bool(consent_granted), "updated_at": updated_at_iso}


def get_learner_consent(db_path: Path, student_id: str) -> dict[str, object]:
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT consent_granted, updated_at FROM learner_consent WHERE student_id = ?",
            (student_id,),
        ).fetchone()
    if not row:
        return {"student_id": student_id, "consent_granted": False, "updated_at": None}
    return {
        "student_id": student_id,
        "consent_granted": bool(row["consent_granted"]),
        "updated_at": row["updated_at"],
    }


def insert_prediction_log(db_path: Path, entry: dict[str, object]) -> int:
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO prediction_logs (
                learner_pseudonym, topic_id, level, prediction_timestamp,
                scheduled_horizon_days, model_version, feature_snapshot_json,
                formula_prediction, ml_prediction, final_prediction,
                relevant_review_events_json, data_source, attempt_kind,
                actual_outcome, actual_score_pct, assessment_timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(entry["learner_pseudonym"]),
                str(entry["topic_id"]),
                str(entry["level"]),
                str(entry["prediction_timestamp"]),
                float(entry["scheduled_horizon_days"]),
                str(entry["model_version"]),
                json.dumps(entry.get("feature_snapshot") or {}),
                float(entry["formula_prediction"]),
                float(entry["ml_prediction"]) if entry.get("ml_prediction") is not None else None,
                float(entry["final_prediction"]),
                json.dumps(entry.get("relevant_review_events") or {}),
                str(entry.get("data_source") or "real_consented"),
                entry.get("attempt_kind"),
                int(entry["actual_outcome"]) if entry.get("actual_outcome") is not None else None,
                float(entry["actual_score_pct"]) if entry.get("actual_score_pct") is not None else None,
                entry.get("assessment_timestamp"),
            ),
        )
        return int(cur.lastrowid or 0)


def resolve_latest_prediction_log(
    db_path: Path,
    *,
    learner_pseudonym: str,
    topic_id: str,
    level: str,
    actual_outcome: int,
    actual_score_pct: float,
    assessment_timestamp: str,
    attempt_kind: str,
) -> bool:
    """Attach an observed outcome to the most recent unresolved prediction for this unit."""
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, prediction_timestamp FROM prediction_logs
            WHERE learner_pseudonym = ? AND topic_id = ? AND level = ?
              AND actual_outcome IS NULL
            ORDER BY id DESC LIMIT 1
            """,
            (learner_pseudonym, topic_id, level),
        ).fetchone()
        if not row:
            return False
        conn.execute(
            """
            UPDATE prediction_logs
            SET actual_outcome = ?, actual_score_pct = ?, assessment_timestamp = ?, attempt_kind = ?
            WHERE id = ?
            """,
            (int(actual_outcome), float(actual_score_pct), str(assessment_timestamp), str(attempt_kind), int(row["id"])),
        )
    return True


def list_prediction_logs(
    db_path: Path,
    *,
    data_source: str | None = None,
    only_resolved: bool = False,
    limit: int = 5000,
) -> list[dict[str, object]]:
    clauses: list[str] = []
    params: list[object] = []
    if data_source and data_source != "all":
        clauses.append("data_source = ?")
        params.append(data_source)
    if only_resolved:
        clauses.append("actual_outcome IS NOT NULL")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(max(1, min(int(limit), 20000)))
    with _connect(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM prediction_logs {where_sql} ORDER BY id DESC LIMIT ?",
            tuple(params),
        ).fetchall()
    out: list[dict[str, object]] = []
    for r in rows:
        out.append(
            {
                "id": int(r["id"]),
                "learner_pseudonym": r["learner_pseudonym"],
                "topic_id": r["topic_id"],
                "level": r["level"],
                "prediction_timestamp": r["prediction_timestamp"],
                "scheduled_horizon_days": float(r["scheduled_horizon_days"]),
                "model_version": r["model_version"],
                "feature_snapshot": json.loads(r["feature_snapshot_json"]),
                "formula_prediction": float(r["formula_prediction"]),
                "ml_prediction": float(r["ml_prediction"]) if r["ml_prediction"] is not None else None,
                "final_prediction": float(r["final_prediction"]),
                "relevant_review_events": json.loads(r["relevant_review_events_json"]),
                "data_source": r["data_source"],
                "attempt_kind": r["attempt_kind"],
                "actual_outcome": int(r["actual_outcome"]) if r["actual_outcome"] is not None else None,
                "actual_score_pct": float(r["actual_score_pct"]) if r["actual_score_pct"] is not None else None,
                "assessment_timestamp": r["assessment_timestamp"],
            }
        )
    return out


def delete_prediction_logs_for_pseudonym(db_path: Path, learner_pseudonym: str) -> int:
    with _connect(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM prediction_logs WHERE learner_pseudonym = ?",
            (learner_pseudonym,),
        )
        return int(cur.rowcount or 0)
