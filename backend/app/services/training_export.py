"""Privacy-conscious pipeline for exporting future consented real-world training rows.

Strictly separates real learner logs (`data_source="real_consented"`) from synthetic
trajectories (`data_source="synthetic"`), hashes learner IDs with a keyed HMAC,
strips all PII (name, email, free-text notes), and extracts features strictly from
events BEFORE each target quiz attempt (zero target leakage).
"""

from __future__ import annotations

import hashlib
import hmac
import os
from datetime import date
from pathlib import Path
from typing import Any

from app.repository import list_kp_attempts, list_student_units
from app.services.catalog import LEVEL_META
from app.services.features import CANDIDATE_FEATURES, extract_features_before_event


def anonymize_student_id(student_id: str, salt: str | None = None) -> str:
    """One-way HMAC-SHA256 pseudonym for learner IDs."""
    key = (salt or os.getenv("TRAINING_EXPORT_SALT") or "kp-local-export-salt").encode("utf-8")
    return hmac.new(key, student_id.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def export_consented_student_rows(
    db_path: Path,
    student_id: str,
    *,
    consent_granted: bool,
    pass_threshold_pct: float = 60.0,
) -> list[dict[str, Any]]:
    """Build anonymized, chronologically leak-free training rows for a consented student."""
    if not consent_granted:
        return []

    pseudo_id = anonymize_student_id(student_id)
    units = list_student_units(db_path, student_id)
    attempts = list_kp_attempts(db_path, student_id)

    attempts_by_unit: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for att in attempts:
        key = (str(att["topic_id"]), str(att["level"]))
        attempts_by_unit.setdefault(key, []).append(att)

    rows: list[dict[str, Any]] = []
    for unit in units:
        topic_id = str(unit["topic_id"])
        level = str(unit["level"])
        diff = int(LEVEL_META.get(level, {"difficulty": 3})["difficulty"])
        raw_events = [
            (date.fromisoformat(str(e[0])), float(e[1]) if e[1] is not None else None, int(e[2]) if e[2] is not None else None)
            for e in (unit.get("events") or [])
        ]
        raw_events.sort(key=lambda e: e[0])
        if len(raw_events) < 2:
            continue

        unit_atts = attempts_by_unit.get((topic_id, level), [])
        prior_events: list[tuple[date, float | None, int | None]] = [raw_events[0]]
        prior_hints: list[float] = []

        for idx, ev in enumerate(raw_events[1:], start=1):
            ev_date, quiz_score, _ = ev
            if quiz_score is not None:
                gap = max(0.0, float((ev_date - prior_events[-1][0]).days))
                feats = extract_features_before_event(
                    difficulty=diff,
                    prior_events=prior_events,
                    days_since_last_review=gap,
                    as_of=ev_date,
                    hint_rates=prior_hints or None,
                )
                row: dict[str, Any] = {
                    "learner_pseudonym": pseudo_id,
                    "unit_key": f"{topic_id}::{level}",
                    "event_date": ev_date.isoformat(),
                    "data_source": "real_consented",
                    **{col: feats[col] for col in CANDIDATE_FEATURES},
                    "recalled_correctly": int(quiz_score >= pass_threshold_pct),
                }
                rows.append(row)

            # Update hint telemetry only AFTER extracting features for this event
            if idx - 1 < len(unit_atts):
                payload = unit_atts[idx - 1].get("payload") or {}
                total_q = max(1, int(payload.get("total_questions") or 1))
                hints_cnt = int(payload.get("hints_used_count") or 0)
                prior_hints.append(min(1.0, hints_cnt / total_q))

            prior_events.append(ev)

    return rows
