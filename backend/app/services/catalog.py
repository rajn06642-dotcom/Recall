"""Content bank loader and server-side grader for KnowledgePulse catalog JSONs.

Loads the 4 curriculum topics x (meta, beginner, intermediate, hard) from
`backend/content/` using topic slugs as canonical string IDs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

CONTENT_DIR = Path(__file__).resolve().parent.parent.parent / "content"
LEVEL_ORDER = ("beginner", "intermediate", "hard")
UNLOCK_THRESHOLD = 70
LEVEL_UNLOCK_THRESHOLDS: dict[str, int] = {
    "beginner": 50,      # strictly > 50% required to unlock Intermediate
    "intermediate": 70,  # >= 70% required to unlock Hard
    "hard": 80,          # >= 80% mastery benchmark at Hard/Advanced
}
MULTI_SELECT_SCORING = "all-or-nothing"


def get_unlock_threshold(level: str) -> int:
    return LEVEL_UNLOCK_THRESHOLDS.get(level, UNLOCK_THRESHOLD)


def meets_unlock_rule(level: str, score: float | None) -> bool:
    """Beginner requires > 50%, Intermediate >= 70%, Hard/Advanced >= 80%."""
    if score is None:
        return False
    if level == "beginner":
        return float(score) > 50.0
    return float(score) >= float(get_unlock_threshold(level))

LEVEL_META: dict[str, dict[str, Any]] = {
    "beginner": {"label": "Beginner", "target_minutes": "5 to 8 min", "difficulty": 2, "hints_allowed": None, "default_count": 6},
    "intermediate": {"label": "Intermediate", "target_minutes": "8 to 12 min", "difficulty": 3, "hints_allowed": 1, "default_count": 6},
    "hard": {"label": "Hard", "target_minutes": "12 to 18 min", "difficulty": 4, "hints_allowed": 0, "default_count": 6},
}

_TOPIC_SLUGS = (
    "python-fundamentals",
    "pandas-analysis",
    "ml-basics",
    "sql-applications",
    "prompt-engineering",
    "data-structures-algorithms",
    "fastapi-backend",
    "deep-learning-nlp",
)


class CatalogService:
    """Loads curriculum topics and grades all 6 question types server-side."""

    def __init__(self, content_dir: Path = CONTENT_DIR) -> None:
        self.content_dir = content_dir
        self._entries: dict[str, dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        self._entries = {}
        for slug in _TOPIC_SLUGS:
            meta_path = self.content_dir / f"{slug}.meta.json"
            if not meta_path.exists():
                continue
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            questions: dict[str, list[dict[str, Any]]] = {}
            for lvl in LEVEL_ORDER:
                q_path = self.content_dir / f"{slug}.{lvl}.json"
                questions[lvl] = json.loads(q_path.read_text(encoding="utf-8")) if q_path.exists() else []
            self._entries[slug] = {"slug": slug, "meta": meta, "questions": questions}

    def list_entries(self) -> list[dict[str, Any]]:
        return [self._entries[s] for s in _TOPIC_SLUGS if s in self._entries]

    def get_entry(self, topic_id: str) -> dict[str, Any] | None:
        return self._entries.get(topic_id)

    def list_subjects(self) -> list[dict[str, str]]:
        seen: dict[str, dict[str, str]] = {}
        for entry in self.list_entries():
            name = str(entry["meta"]["topic"]["subject"])
            slug = name.lower().replace(" ", "-")
            if slug not in seen:
                seen[slug] = {"slug": slug, "name": name, "description": f"{name} curriculum track."}
        return list(seen.values())

    def get_raw_questions(self, topic_id: str, level: str) -> list[dict[str, Any]]:
        entry = self.get_entry(topic_id)
        if not entry:
            return []
        safe_level = level if level in LEVEL_ORDER else "beginner"
        return entry["questions"].get(safe_level, [])

    def get_public_questions(
        self, topic_id: str, level: str, count: int | None = None
    ) -> list[dict[str, Any]]:
        raw = self.get_raw_questions(topic_id, level)
        if count is not None and count > 0:
            raw = raw[:count]
        return [strip_answers_from_question(q) for q in raw]

    def total_question_stats(self) -> dict[str, Any]:
        total = 0
        valid = 0
        seen_prompts: set[str] = set()
        duplicates = 0
        for entry in self.list_entries():
            for lvl in LEVEL_ORDER:
                for q in entry["questions"][lvl]:
                    total += 1
                    prompt = str(q.get("prompt", "")).strip().lower()
                    if prompt in seen_prompts:
                        duplicates += 1
                    seen_prompts.add(prompt)
                    if prompt and (q.get("options") or q.get("sub_questions")):
                        valid += 1
        return {
            "total_seed_questions": total,
            "valid_questions": valid,
            "invalid_questions": total - valid,
            "duplicate_prompts": duplicates,
            "single_correct_check_passed": (total - valid) == 0,
        }


def strip_answers_from_question(q: dict[str, Any]) -> dict[str, Any]:
    """Never expose correct_answer, correct_answers, explanation, or reasons on GET."""
    base: dict[str, Any] = {
        "id": q["id"],
        "type": q["type"],
        "level": q["level"],
        "prompt": q["prompt"],
        "tags": list(q.get("tags") or []),
    }
    if q.get("scenario"):
        base["scenario"] = dict(q["scenario"])
    if q.get("code"):
        base["code"] = dict(q["code"])
    if q.get("hint"):
        base["hint"] = q["hint"]
    if q.get("options") is not None:
        base["options"] = list(q["options"])
    if q.get("sub_questions"):
        base["sub_questions"] = [
            {
                "id": sub["id"],
                "prompt": sub["prompt"],
                "options": list(sub["options"]),
            }
            for sub in q["sub_questions"]
        ]
    return base


def grade_question(q: dict[str, Any], submitted_answer: Any) -> dict[str, Any]:
    """Server-side grading matching gradeQuestion() semantics in mockApi.js."""
    q_type = q.get("type", "mcq")

    if q_type == "multi_select":
        chosen = sorted(submitted_answer) if isinstance(submitted_answer, list) else []
        expected = sorted(q.get("correct_answers") or [])
        correct = len(chosen) == len(expected) and all(a == b for a, b in zip(chosen, expected))
        return {
            "id": q["id"],
            "type": q_type,
            "prompt": q["prompt"],
            "correct": correct,
            "your_answer": chosen,
            "correct_answer": list(q.get("correct_answers") or []),
            "explanation": q.get("explanation", ""),
            "real_world_takeaway": q.get("real_world_takeaway", ""),
            "wrong_option_reasons": dict(q.get("wrong_option_reasons") or {}),
        }

    if q_type == "case_study":
        sub_map = submitted_answer if isinstance(submitted_answer, dict) else {}
        sub_reviews = []
        for sub in q.get("sub_questions") or []:
            yours = str(sub_map.get(sub["id"], ""))
            sub_reviews.append(
                {
                    "id": sub["id"],
                    "prompt": sub["prompt"],
                    "correct": yours == sub.get("correct_answer", ""),
                    "your_answer": yours,
                    "correct_answer": sub.get("correct_answer", ""),
                    "explanation": sub.get("explanation", ""),
                }
            )
        return {
            "id": q["id"],
            "type": q_type,
            "prompt": q["prompt"],
            "correct": bool(sub_reviews) and all(s["correct"] for s in sub_reviews),
            "your_answer": " · ".join(s["your_answer"] for s in sub_reviews),
            "correct_answer": " · ".join(s["correct_answer"] for s in sub_reviews),
            "sub_reviews": sub_reviews,
            "explanation": q.get("explanation", ""),
            "real_world_takeaway": q.get("real_world_takeaway", ""),
            "wrong_option_reasons": {},
        }

    yours = "" if submitted_answer is None else str(submitted_answer)
    expected_ans = str(q.get("correct_answer", ""))
    return {
        "id": q["id"],
        "type": q_type,
        "prompt": q["prompt"],
        "correct": yours == expected_ans,
        "your_answer": yours,
        "correct_answer": expected_ans,
        "explanation": q.get("explanation", ""),
        "real_world_takeaway": q.get("real_world_takeaway", ""),
        "wrong_option_reasons": dict(q.get("wrong_option_reasons") or {}),
    }


def next_level_recommendation(current_level: str, accuracy: int, risk: str) -> dict[str, str]:
    """Rule-based recommendation (not ML output): Beginner >50%, Intermediate >=70%, Hard >=80%."""
    if risk == "high":
        return {
            "recommended_level": current_level,
            "action": "revise",
            "reason": f"Rule-based recommendation: forgetting risk for {LEVEL_META[current_level]['label']} is High — revise this level first.",
        }
    idx = LEVEL_ORDER.index(current_level) if current_level in LEVEL_ORDER else 0
    next_lvl = LEVEL_ORDER[idx + 1] if idx + 1 < len(LEVEL_ORDER) else None
    threshold = get_unlock_threshold(current_level)
    rule_label = f"above {threshold}%" if current_level == "beginner" else f"{threshold}% or higher"
    passed = meets_unlock_rule(current_level, accuracy)
    if passed and next_lvl:
        return {
            "recommended_level": next_lvl,
            "action": "advance",
            "reason": f"Rule-based recommendation: you scored {rule_label} — try {LEVEL_META[next_lvl]['label']} next.",
        }
    if not passed:
        return {
            "recommended_level": current_level,
            "action": "repeat",
            "reason": f"Rule-based recommendation: score needs {rule_label} — repeat {LEVEL_META[current_level]['label']} before advancing.",
        }
    return {
        "recommended_level": "hard",
        "action": "maintain",
        "reason": "Rule-based recommendation: all levels met the unlock rule (Hard >= 80%) — review Hard cases periodically.",
    }
