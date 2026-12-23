"""MongoDB persistence backend used when MONGODB_URI is configured.

Mirrors every repository function in `app.repository` so routes, retention,
planner, quiz, and auth code remain completely storage-agnostic.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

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

_CLIENT_CACHE: dict[tuple[str, str], Any] = {}


def is_mongo_enabled() -> bool:
    return bool((os.getenv("MONGODB_URI") or "").strip())


def get_mongo_db(uri: str | None = None, db_name: str | None = None) -> Any:
    """Return a cached pymongo Database handle and ensure core indexes exist."""
    resolved_uri = (uri or os.getenv("MONGODB_URI") or "").strip()
    resolved_db = (db_name or os.getenv("MONGODB_DB_NAME") or "recall_db").strip() or "recall_db"
    if not resolved_uri:
        raise RuntimeError("MONGODB_URI is not configured.")
    key = (resolved_uri, resolved_db)
    if key in _CLIENT_CACHE:
        return _CLIENT_CACHE[key][resolved_db]

    from pymongo import ASCENDING, MongoClient

    client = MongoClient(resolved_uri, serverSelectionTimeoutMS=8000)
    db = client[resolved_db]
    db["students"].create_index([("email", ASCENDING)], unique=True)
    db["students"].create_index([("id", ASCENDING)], unique=True)
    db["kp_units"].create_index(
        [("student_id", ASCENDING), ("topic_id", ASCENDING), ("level", ASCENDING)],
        unique=True,
    )
    db["kp_attempts"].create_index([("id", ASCENDING)], unique=True)
    db["kp_attempts"].create_index([("student_id", ASCENDING), ("created_at", ASCENDING)])
    db["kp_generated_quizzes"].create_index([("quiz_id", ASCENDING)], unique=True)
    db["kp_plan_items"].create_index([("student_id", ASCENDING), ("completed", ASCENDING)])
    db["kp_completed_challenges"].create_index(
        [("student_id", ASCENDING), ("topic_id", ASCENDING), ("challenge_id", ASCENDING)],
        unique=True,
    )
    db["topics"].create_index([("subject", ASCENDING), ("title", ASCENDING)], unique=True)
    db["learner_profiles"].create_index([("student_id", ASCENDING)], unique=True)
    db["topic_memory_states"].create_index(
        [("student_id", ASCENDING), ("topic_id", ASCENDING), ("level", ASCENDING)],
        unique=True,
    )
    db["schema_migrations"].update_one(
        {"version": "v3_learner_profiles_and_topic_states"},
        {"$setOnInsert": {"version": "v3_learner_profiles_and_topic_states", "applied_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    db["schema_migrations"].update_one(
        {"version": "v2_kp_multi_student_indexes"},
        {"$setOnInsert": {"version": "v2_kp_multi_student_indexes", "applied_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    _CLIENT_CACHE[key] = client
    return db


def close_mongo_clients() -> None:
    """Close cached MongoClient connections cleanly on application shutdown."""
    for client in list(_CLIENT_CACHE.values()):
        try:
            client.close()
        except Exception:
            pass
    _CLIENT_CACHE.clear()


def _to_iso_date(value: date | str) -> str:
    if isinstance(value, date):
        return value.isoformat()
    return date.fromisoformat(str(value)).isoformat()


def _next_seq(db: Any, name: str) -> str:
    from pymongo import ReturnDocument

    doc = db["counters"].find_one_and_update(
        {"_id": name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return str(doc["seq"])


def _fetch_events(db: Any, topic_id: str) -> list[tuple[date, float | None, int | None]]:
    events: list[tuple[date, float | None, int | None]] = []
    for r in db["study_logs"].find({"topic_id": topic_id}):
        events.append((date.fromisoformat(str(r["date"])), None, r.get("self_rating")))
    for r in db["quiz_attempts"].find({"topic_id": topic_id}):
        events.append((date.fromisoformat(str(r["date"])), float(r["score_pct"]), None))
    events.sort(key=lambda item: item[0])
    return events


def _recompute_stability(
    db: Any, topic_id: str, difficulty: int, params: RetentionParams
) -> float:
    events = _fetch_events(db, topic_id)
    new_s, _ = recompute_topic_stability(difficulty, events, params)
    db["topics"].update_one({"id": topic_id}, {"$set": {"stability_days": new_s}})
    return new_s


# ---------------------------------------------------------------------------
# Legacy /api/* functions
# ---------------------------------------------------------------------------


def add_topic(
    subject: str,
    title: str,
    difficulty: int,
    params: RetentionParams = DEFAULT_PARAMS,
) -> str:
    if not 1 <= difficulty <= 5:
        raise ValueError("Difficulty must be between 1 and 5.")
    clean_subject = subject.strip()
    clean_title = title.strip()
    if not clean_subject or not clean_title:
        raise ValueError("Subject and title are required.")

    db = get_mongo_db()
    if db["topics"].find_one({"subject": clean_subject, "title": clean_title}):
        raise FileExistsError(f"Topic '{clean_title}' in '{clean_subject}' already exists.")

    tid = _next_seq(db, "topics")
    initial_s = initial_stability_for_difficulty(difficulty, params)
    db["topics"].insert_one(
        {
            "id": tid,
            "subject": clean_subject,
            "title": clean_title,
            "difficulty": int(difficulty),
            "stability_days": float(initial_s),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return tid


def list_topics() -> list[dict[str, object]]:
    db = get_mongo_db()
    docs = db["topics"].find({}, {"_id": 0}).sort([("subject", 1), ("title", 1)])
    return [
        {
            "id": str(d["id"]),
            "subject": str(d["subject"]),
            "title": str(d["title"]),
            "difficulty": int(d["difficulty"]),
            "stability_days": float(d["stability_days"]),
            "created_at": str(d.get("created_at", "")),
        }
        for d in docs
    ]


def log_study(
    topic_id: str,
    log_date: date | str,
    activity_type: str = "revision",
    self_rating: int | None = None,
    params: RetentionParams = DEFAULT_PARAMS,
) -> float:
    if activity_type not in ("study", "revision", "quiz"):
        raise ValueError("activity_type must be 'study', 'revision', or 'quiz'.")
    if self_rating is not None and not 1 <= self_rating <= 4:
        raise ValueError("self_rating must be between 1 and 4.")

    db = get_mongo_db()
    topic = db["topics"].find_one({"id": str(topic_id)})
    if not topic:
        raise LookupError(f"Topic {topic_id} not found.")

    when = _to_iso_date(log_date or date.today())
    db["study_logs"].insert_one(
        {
            "id": _next_seq(db, "study_logs"),
            "topic_id": str(topic_id),
            "date": when,
            "activity_type": activity_type,
            "self_rating": self_rating,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return _recompute_stability(db, str(topic_id), int(topic["difficulty"]), params)


def log_quiz_attempt(
    topic_id: str,
    attempt_date: date | str,
    score_pct: float,
    total_questions: int = 5,
    params: RetentionParams = DEFAULT_PARAMS,
) -> float:
    if not 0 <= score_pct <= 100:
        raise ValueError("score_pct must be between 0 and 100.")
    if total_questions <= 0:
        raise ValueError("total_questions must be positive.")

    db = get_mongo_db()
    topic = db["topics"].find_one({"id": str(topic_id)})
    if not topic:
        raise LookupError(f"Topic {topic_id} not found.")

    when = _to_iso_date(attempt_date or date.today())
    db["quiz_attempts"].insert_one(
        {
            "id": _next_seq(db, "quiz_attempts"),
            "topic_id": str(topic_id),
            "date": when,
            "score_pct": float(score_pct),
            "total_questions": int(total_questions),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return _recompute_stability(db, str(topic_id), int(topic["difficulty"]), params)


def get_topic_risk_snapshots(
    as_of: date | None = None,
    params: RetentionParams = DEFAULT_PARAMS,
) -> list[TopicRiskSnapshot]:
    ref_date = as_of or date.today()
    db = get_mongo_db()
    topics = list(db["topics"].find({}))
    snapshots: list[TopicRiskSnapshot] = []

    for topic in topics:
        tid = str(topic["id"])
        diff = int(topic["difficulty"])
        events = _fetch_events(db, tid)
        stability, last_date = recompute_topic_stability(diff, events, params)
        quiz_scores = [e[1] for e in events if e[1] is not None]
        last_quiz_score = float(quiz_scores[-1]) if quiz_scores else None
        if last_date is None:
            days_since = 0.0
            retention = 0.0
            fw_date = ref_date
        else:
            days_since = max(0.0, float((ref_date - last_date).days))
            retention = compute_retention(days_since, stability)
            fw_date = compute_forgetting_window(last_date, stability, params.target_threshold)

        snapshots.append(
            TopicRiskSnapshot(
                topic_id=tid,
                subject=str(topic["subject"]),
                title=str(topic["title"]),
                difficulty=diff,
                last_revision_date=last_date.isoformat() if last_date else None,
                days_since_revision=days_since,
                stability_days=stability,
                retention=round(retention, 4),
                risk_tier=classify_risk(retention),
                forgetting_window_date=fw_date.isoformat(),
                last_quiz_score_pct=round(last_quiz_score, 1) if last_quiz_score is not None else None,
                review_count=len(events),
                events=[(d.isoformat(), q, sr) for d, q, sr in events],
            )
        )

    snapshots.sort(key=lambda s: (RISK_PRIORITY[s.risk_tier], s.retention, s.forgetting_window_date))
    return snapshots


def save_revision_plan(
    plan: RevisionPlan,
    daily_budget_minutes: int,
    source: str,
) -> str:
    db = get_mongo_db()
    pid = _next_seq(db, "revision_plans")
    db["revision_plans"].insert_one(
        {
            "id": pid,
            "plan_date": plan.plan_date,
            "daily_budget_minutes": int(daily_budget_minutes),
            "source": source,
            "plan_json": plan.model_dump_json(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return pid


def get_latest_revision_plan() -> tuple[RevisionPlan, str, int, str] | None:
    db = get_mongo_db()
    row = db["revision_plans"].find_one({}, sort=[("created_at", -1)])
    if not row:
        return None
    return (
        RevisionPlan.model_validate_json(row["plan_json"]),
        str(row["source"]),
        int(row["daily_budget_minutes"]),
        str(row["plan_date"]),
    )


def save_flagged_question(
    topic_id: str,
    stem: str,
    options: list[str],
    correct_index: int,
    explanation: str,
    reason: str = "Reported by learner",
) -> str:
    if len(options) != 4:
        raise ValueError("options must contain exactly 4 items.")
    if not 0 <= correct_index <= 3:
        raise ValueError("correct_index must be between 0 and 3.")
    db = get_mongo_db()
    if not db["topics"].find_one({"id": str(topic_id)}):
        raise LookupError(f"Topic {topic_id} not found.")
    fid = _next_seq(db, "flagged_questions")
    db["flagged_questions"].insert_one(
        {
            "id": fid,
            "topic_id": str(topic_id),
            "stem": stem.strip(),
            "options": options,
            "correct_index": int(correct_index),
            "explanation": explanation.strip(),
            "reason": (reason.strip() or "Reported by learner"),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return fid


def get_progress_series(
    days: int = 30,
    as_of: date | None = None,
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    ref_date = as_of or date.today()
    start = ref_date - timedelta(days=days - 1)
    db = get_mongo_db()

    topics = list(db["topics"].find({}))
    events_by_topic: dict[str, list[tuple[date, float | None, int | None]]] = {
        str(t["id"]): _fetch_events(db, str(t["id"])) for t in topics
    }

    retention_series: list[dict[str, object]] = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        retentions: list[float] = []
        for topic in topics:
            tid = str(topic["id"])
            events = events_by_topic[tid]
            prior = [e for e in events if e[0] <= day]
            last_date = prior[-1][0] if prior else day
            days_since = max(0.0, float((day - last_date).days))
            retentions.append(compute_retention(days_since, float(topic["stability_days"])))
        avg_ret = sum(retentions) / len(retentions) if retentions else 0.0
        retention_series.append({"date": day.isoformat(), "avg_retention": round(avg_ret, 4)})

    by_date: dict[str, list[float]] = {}
    for qa in db["quiz_attempts"].find({"date": {"$gte": start.isoformat(), "$lte": ref_date.isoformat()}}):
        d = str(qa["date"])
        by_date.setdefault(d, []).append(float(qa["score_pct"]))
    quiz_series = [
        {
            "date": d,
            "avg_score_pct": round(sum(scores) / len(scores), 1),
            "attempts": len(scores),
        }
        for d, scores in sorted(by_date.items())
    ]

    topic_titles = {str(t["id"]): str(t["title"]) for t in topics}
    flagged = [
        {
            "id": str(f["id"]),
            "topic_title": topic_titles.get(str(f["topic_id"]), str(f["topic_id"])),
            "stem": str(f["stem"]),
            "reason": str(f["reason"]),
            "created_at": str(f["created_at"]),
        }
        for f in db["flagged_questions"].find({}).sort("created_at", -1)
    ]
    return retention_series, quiz_series, flagged


# ---------------------------------------------------------------------------
# KnowledgePulse Multi-Student Compatibility Functions
# ---------------------------------------------------------------------------


def create_student(student_id: str, name: str, email: str, password_hash: str) -> dict[str, str]:
    from pymongo.errors import DuplicateKeyError

    clean_email = email.strip().lower()
    db = get_mongo_db()
    try:
        db["students"].insert_one(
            {
                "id": student_id,
                "name": name.strip(),
                "email": clean_email,
                "password_hash": password_hash,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    except DuplicateKeyError as exc:
        raise FileExistsError(f"Email '{clean_email}' is already registered.") from exc
    return {"id": student_id, "name": name.strip(), "email": clean_email}


def get_student_by_email(email: str) -> dict[str, str] | None:
    clean_email = email.strip().lower()
    doc = get_mongo_db()["students"].find_one({"email": clean_email}, {"_id": 0})
    return dict(doc) if doc else None


def get_student_by_id(student_id: str) -> dict[str, str] | None:
    doc = get_mongo_db()["students"].find_one({"id": student_id}, {"_id": 0})
    return dict(doc) if doc else None


def upsert_unit(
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
    get_mongo_db()["kp_units"].update_one(
        {"student_id": student_id, "topic_id": topic_id, "level": level},
        {
            "$set": {
                "student_id": student_id,
                "topic_id": topic_id,
                "level": level,
                "best_score": best_score,
                "last_attempt": last_attempt,
                "stability_days": float(stability_days),
                "review_count": int(review_count),
                "unlocked": bool(unlocked),
                "events": events,
            }
        },
        upsert=True,
    )


def get_student_unit(student_id: str, topic_id: str, level: str) -> dict[str, object] | None:
    doc = get_mongo_db()["kp_units"].find_one(
        {"student_id": student_id, "topic_id": topic_id, "level": level}, {"_id": 0}
    )
    if not doc:
        return None
    doc["unlocked"] = bool(doc.get("unlocked"))
    doc["events"] = list(doc.get("events") or [])
    return doc


def list_student_units(student_id: str) -> list[dict[str, object]]:
    docs = get_mongo_db()["kp_units"].find({"student_id": student_id}, {"_id": 0})
    out = []
    for doc in docs:
        doc["unlocked"] = bool(doc.get("unlocked"))
        doc["events"] = list(doc.get("events") or [])
        out.append(doc)
    return out


def save_kp_attempt(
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
    get_mongo_db()["kp_attempts"].insert_one(
        {
            "id": attempt_id,
            "student_id": student_id,
            "topic_id": topic_id,
            "level": level,
            "accuracy": float(accuracy),
            "correct_answers": int(correct_answers),
            "total_questions": int(total_questions),
            "created_at": created_at_iso,
            "payload": payload,
        }
    )


def get_kp_attempt(attempt_id: str) -> tuple[str, dict[str, object]] | None:
    doc = get_mongo_db()["kp_attempts"].find_one({"id": attempt_id}, {"_id": 0})
    if not doc:
        return None
    return str(doc["student_id"]), dict(doc["payload"])


def list_kp_attempts(student_id: str) -> list[dict[str, object]]:
    docs = (
        get_mongo_db()["kp_attempts"]
        .find(
            {"student_id": student_id},
            {"_id": 0},
        )
        .sort("created_at", 1)
    )
    return [dict(d) for d in docs]


def store_generated_quiz(
    quiz_id: str,
    student_id: str | None,
    topic_id: str,
    level: str,
    source: str,
    verified: bool,
    questions: list[dict[str, object]],
    expires_at_iso: str,
) -> None:
    get_mongo_db()["kp_generated_quizzes"].replace_one(
        {"quiz_id": quiz_id},
        {
            "quiz_id": quiz_id,
            "student_id": student_id,
            "topic_id": topic_id,
            "level": level,
            "source": source,
            "verified": bool(verified),
            "questions": questions,
            "expires_at": expires_at_iso,
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        upsert=True,
    )


def list_recent_quiz_stems(topic_id: str, level: str, limit: int = 20) -> list[str]:
    docs = (
        get_mongo_db()["kp_generated_quizzes"]
        .find({"topic_id": topic_id, "level": level}, {"_id": 0, "questions": 1})
        .sort("created_at", -1)
        .limit(6)
    )
    stems: list[str] = []
    seen: set[str] = set()
    for doc in docs:
        for item in doc.get("questions") or []:
            prompt = str(item.get("prompt") or item.get("stem") or "").strip()
            if prompt and prompt not in seen:
                seen.add(prompt)
                stems.append(prompt)
                if len(stems) >= limit:
                    return stems
    return stems


def get_generated_quiz(quiz_id: str) -> dict[str, object] | None:
    doc = get_mongo_db()["kp_generated_quizzes"].find_one({"quiz_id": quiz_id}, {"_id": 0})
    if not doc:
        return None
    return {
        "quiz_id": str(doc["quiz_id"]),
        "student_id": doc.get("student_id"),
        "topic_id": str(doc["topic_id"]),
        "level": str(doc["level"]),
        "source": str(doc["source"]),
        "verified": bool(doc.get("verified")),
        "questions": list(doc.get("questions") or []),
        "expires_at": str(doc["expires_at"]),
    }


def save_kp_plan_items(student_id: str, items: list[dict[str, object]]) -> None:
    coll = get_mongo_db()["kp_plan_items"]
    coll.delete_many({"student_id": student_id})
    if items:
        coll.insert_many(
            [
                {
                    "id": str(item["id"]),
                    "student_id": student_id,
                    "topic_id": str(item["topic_id"]),
                    "topic_name": str(item["topic_name"]),
                    "level": str(item["level"]),
                    "due_date": str(item["due_date"]),
                    "minutes": int(item["minutes"]),
                    "priority": str(item["priority"]),
                    "risk": str(item["risk"]),
                    "why_now": str(item.get("why_now", "")),
                    "source": str(item.get("source", "fallback")),
                    "completed": False,
                }
                for item in items
            ]
        )


def get_kp_plan_items(student_id: str) -> list[dict[str, object]]:
    docs = (
        get_mongo_db()["kp_plan_items"]
        .find(
            {"student_id": student_id, "completed": False},
            {"_id": 0, "student_id": 0, "completed": 0},
        )
        .sort("due_date", 1)
    )
    return [dict(d) for d in docs]


def complete_kp_plan_item(student_id: str, item_id: str) -> dict[str, object] | None:
    from pymongo import ReturnDocument

    doc = get_mongo_db()["kp_plan_items"].find_one_and_update(
        {"id": item_id, "student_id": student_id},
        {"$set": {"completed": True}},
        projection={"_id": 0},
        return_document=ReturnDocument.AFTER,
    )
    return dict(doc) if doc else None


def set_challenge_completed(student_id: str, topic_id: str, challenge_id: str, completed: bool) -> None:
    coll = get_mongo_db()["kp_completed_challenges"]
    if completed:
        coll.update_one(
            {"student_id": student_id, "topic_id": topic_id, "challenge_id": challenge_id},
            {"$set": {"student_id": student_id, "topic_id": topic_id, "challenge_id": challenge_id}},
            upsert=True,
        )
    else:
        coll.delete_one({"student_id": student_id, "topic_id": topic_id, "challenge_id": challenge_id})


def get_completed_challenges(student_id: str, topic_id: str) -> set[str]:
    docs = get_mongo_db()["kp_completed_challenges"].find(
        {"student_id": student_id, "topic_id": topic_id}, {"_id": 0, "challenge_id": 1}
    )
    return {str(d["challenge_id"]) for d in docs}


def save_kp_recommendation(
    rec_id: str,
    student_id: str,
    topic_id: str,
    level: str,
    created_at_iso: str,
    payload: dict[str, object],
) -> None:
    get_mongo_db()["kp_recommendations"].insert_one(
        {
            "id": rec_id,
            "student_id": student_id,
            "topic_id": topic_id,
            "level": level,
            "created_at": created_at_iso,
            "payload": payload,
        }
    )


def list_kp_recommendations(student_id: str, limit: int = 12) -> list[dict[str, object]]:
    docs = (
        get_mongo_db()["kp_recommendations"]
        .find({"student_id": student_id}, {"_id": 0, "payload": 1})
        .sort("created_at", -1)
        .limit(limit)
    )
    return [dict(d["payload"]) for d in docs]


def save_learning_session(
    session_id: str,
    student_id: str,
    topic_id: str,
    level: str,
    session_type: str,
    duration_minutes: int,
    notes: str,
    timestamp_iso: str,
) -> dict[str, object]:
    doc = {
        "id": session_id,
        "student_id": student_id,
        "topic_id": topic_id,
        "level": level,
        "session_type": session_type,
        "duration_minutes": duration_minutes,
        "notes": notes,
        "timestamp": timestamp_iso,
    }
    get_mongo_db()["kp_learning_sessions"].insert_one(dict(doc))
    return doc


def list_learning_sessions(student_id: str, limit: int = 50) -> list[dict[str, object]]:
    docs = (
        get_mongo_db()["kp_learning_sessions"]
        .find({"student_id": student_id}, {"_id": 0})
        .sort("timestamp", -1)
        .limit(limit)
    )
    return [dict(d) for d in docs]


def save_kp_feedback(
    fb_id: str,
    student_id: str,
    item_type: str,
    item_id: str,
    rating: str,
    flag_reason: str,
    comment: str,
    created_at_iso: str,
) -> None:
    get_mongo_db()["kp_feedback"].insert_one(
        {
            "id": fb_id,
            "student_id": student_id,
            "item_type": item_type,
            "item_id": item_id,
            "rating": rating,
            "flag_reason": flag_reason,
            "comment": comment,
            "created_at": created_at_iso,
        }
    )


def delete_student_account(student_id: str) -> None:
    db = get_mongo_db()
    for coll_name in (
        "kp_units",
        "kp_attempts",
        "kp_generated_quizzes",
        "kp_plan_items",
        "kp_completed_challenges",
        "kp_recommendations",
        "kp_learning_sessions",
        "kp_feedback",
        "learner_profiles",
        "topic_memory_states",
    ):
        db[coll_name].delete_many({"student_id": student_id})
    db["students"].delete_one({"id": student_id})


def save_learner_profile(student_id: str, profile: dict[str, object], updated_at_iso: str) -> None:
    get_mongo_db()["learner_profiles"].replace_one(
        {"student_id": student_id},
        {"student_id": student_id, "profile": profile, "updated_at": updated_at_iso},
        upsert=True,
    )


def get_learner_profile(student_id: str) -> dict[str, object] | None:
    doc = get_mongo_db()["learner_profiles"].find_one({"student_id": student_id}, {"_id": 0})
    return dict(doc["profile"]) if doc and isinstance(doc.get("profile"), dict) else None


def save_topic_memory_state(
    student_id: str, topic_id: str, level: str, state_data: dict[str, object], updated_at_iso: str
) -> None:
    get_mongo_db()["topic_memory_states"].replace_one(
        {"student_id": student_id, "topic_id": topic_id, "level": level},
        {"student_id": student_id, "topic_id": topic_id, "level": level, "state": state_data, "updated_at": updated_at_iso},
        upsert=True,
    )


def get_topic_memory_state(student_id: str, topic_id: str, level: str) -> dict[str, object] | None:
    doc = get_mongo_db()["topic_memory_states"].find_one(
        {"student_id": student_id, "topic_id": topic_id, "level": level}, {"_id": 0}
    )
    return dict(doc["state"]) if doc and isinstance(doc.get("state"), dict) else None


def list_topic_memory_states(student_id: str) -> list[dict[str, object]]:
    docs = get_mongo_db()["topic_memory_states"].find({"student_id": student_id}, {"_id": 0, "state": 1})
    return [dict(d["state"]) for d in docs if isinstance(d.get("state"), dict)]


def get_plan_completion_stats(student_id: str) -> tuple[int, int]:
    coll = get_mongo_db()["kp_plan_items"]
    total = coll.count_documents({"student_id": student_id})
    if total == 0:
        return 0, 0
    done = coll.count_documents({"student_id": student_id, "completed": True})
    return int(done), int(total)
