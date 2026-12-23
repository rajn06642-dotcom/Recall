"""Personalized LearnerProfile and TopicMemoryState services.

Implements progressive Empirical-Bayes personalization from conservative
population defaults, strict user-level data isolation, duplicate event
protection, historical replay, and evidence-based prediction explanations.

Never assigns unsupported psychological learning styles or permanent intelligence labels.
"""

from __future__ import annotations

import statistics
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from app.repository import (
    get_learner_profile,
    get_plan_completion_stats,
    get_student_unit,
    get_topic_memory_state,
    list_kp_attempts,
    list_student_units,
    list_topic_memory_states,
    save_learner_profile,
    save_topic_memory_state,
)
from app.services.catalog import LEVEL_META, LEVEL_ORDER
from app.services.retention import replay_adaptive_memory

# Conservative population priors for cold-start / shrinkage
PRIOR_ACCURACY_PCT = 70.0
PRIOR_STABILITY_DAYS = 8.0
PRIOR_CONSISTENCY = 0.50
SHRINKAGE_K = 5.0


def _shrink(raw_value: float, n: int, prior: float, k: float = SHRINKAGE_K) -> float:
    """Empirical-Bayes shrinkage: alpha * raw + (1 - alpha) * prior."""
    if n <= 0:
        return prior
    alpha = n / (n + k)
    return alpha * raw_value + (1.0 - alpha) * prior


class TopicMemoryStateService:
    """Maintains isolated per-(student, topic, level) memory states with deduplication."""

    @staticmethod
    def replay_from_events(
        db_path: Path,
        student_id: str,
        topic_id: str,
        level: str,
        difficulty: int,
        events: list[tuple[date, float | None, int | None]],
        *,
        processed_keys: list[str] | None = None,
        as_of: date | None = None,
        persist: bool = True,
    ) -> dict[str, Any]:
        ref = as_of or date.today()
        st = replay_adaptive_memory(difficulty, events, as_of=ref)
        serialized_events = [
            [d.isoformat(), sc, sr]
            for d, sc, sr in sorted(events, key=lambda e: e[0])
        ]
        state_dict: dict[str, Any] = {
            "student_id": student_id,
            "topic_id": topic_id,
            "level": level,
            "difficulty": int(difficulty),
            "stability_days": st.stability_days,
            "retrievability": st.retrievability,
            "immediate_recall": st.immediate_recall,
            "review_count": st.review_count,
            "successful_retrievals": st.successful_retrievals,
            "failed_retrievals": st.failed_retrievals,
            "consecutive_successes": st.consecutive_successes,
            "days_since_last_review": st.days_since_last_review,
            "last_spacing_days": st.last_spacing_days,
            "mean_spacing_days": st.mean_spacing_days,
            "last_quiz_score_pct": st.last_quiz_score_pct,
            "last_self_rating": st.last_self_rating,
            "historical_forgetting_rate": st.historical_forgetting_rate,
            "last_review_date": st.last_review_date.isoformat() if st.last_review_date else None,
            "forgetting_window_date": st.forgetting_window_date.isoformat(),
            "risk_tier": st.risk_tier,
            "events": serialized_events,
            "processed_event_keys": list(processed_keys or [])[-200:],
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if persist:
            save_topic_memory_state(db_path, student_id, topic_id, level, state_dict, state_dict["updated_at"])
        return state_dict

    @classmethod
    def record_event(
        cls,
        db_path: Path,
        student_id: str,
        topic_id: str,
        level: str,
        difficulty: int,
        event_date: date,
        quiz_score_pct: float | None = None,
        self_rating: int | None = None,
        *,
        event_key: str | None = None,
    ) -> tuple[dict[str, Any], bool]:
        """Incrementally record an event; returns (state_dict, was_applied).

        If `event_key` was already processed for this (student, topic, level),
        returns `(existing_state, False)` without double-counting.
        """
        existing = get_topic_memory_state(db_path, student_id, topic_id, level)
        if existing is None:
            unit = get_student_unit(db_path, student_id, topic_id, level)
            raw_events = list(unit.get("events") or []) if unit else []
            keys: list[str] = []
        else:
            raw_events = list(existing.get("events") or [])
            keys = list(existing.get("processed_event_keys") or [])

        if event_key and event_key in keys:
            return existing if existing is not None else cls.replay_from_events(
                db_path, student_id, topic_id, level, difficulty, [], processed_keys=keys
            ), False

        if event_key:
            keys.append(event_key)

        parsed = [
            (date.fromisoformat(str(e[0])), float(e[1]) if e[1] is not None else None, int(e[2]) if e[2] is not None else None)
            for e in raw_events
        ]
        parsed.append((event_date, quiz_score_pct, self_rating))
        updated = cls.replay_from_events(
            db_path,
            student_id,
            topic_id,
            level,
            difficulty,
            parsed,
            processed_keys=keys,
            as_of=max(date.today(), event_date),
            persist=True,
        )
        return updated, True

    @classmethod
    def get_or_sync(
        cls,
        db_path: Path,
        student_id: str,
        topic_id: str,
        level: str,
        difficulty: int,
        as_of: date | None = None,
    ) -> dict[str, Any]:
        unit = get_student_unit(db_path, student_id, topic_id, level)
        raw_events = list(unit.get("events") or []) if unit else []
        parsed = [
            (date.fromisoformat(str(e[0])), float(e[1]) if e[1] is not None else None, int(e[2]) if e[2] is not None else None)
            for e in raw_events
        ]
        existing = get_topic_memory_state(db_path, student_id, topic_id, level)
        keys = list(existing.get("processed_event_keys") or []) if existing else []
        return cls.replay_from_events(
            db_path, student_id, topic_id, level, difficulty, parsed, processed_keys=keys, as_of=as_of, persist=True
        )


class LearnerProfileService:
    """Computes progressive, regularized per-learner statistics strictly isolated by student_id."""

    @staticmethod
    def compute_and_save(
        db_path: Path,
        student_id: str,
        as_of: date | None = None,
    ) -> dict[str, Any]:
        ref = as_of or date.today()
        attempts = list_kp_attempts(db_path, student_id)
        units = list_student_units(db_path, student_id)
        done_plan, total_plan = get_plan_completion_stats(db_path, student_id)

        n_attempts = len(attempts)
        alpha = round(n_attempts / (n_attempts + SHRINKAGE_K), 4) if n_attempts > 0 else 0.0

        scores = [float(a["accuracy"]) for a in attempts]
        raw_avg_acc = sum(scores) / len(scores) if scores else PRIOR_ACCURACY_PCT
        avg_acc = round(_shrink(raw_avg_acc, n_attempts, PRIOR_ACCURACY_PCT), 2)

        recent_scores = scores[-5:]
        raw_recent = sum(recent_scores) / len(recent_scores) if recent_scores else PRIOR_ACCURACY_PCT
        recent_acc = round(_shrink(raw_recent, len(recent_scores), PRIOR_ACCURACY_PCT), 2)

        # Difficulty-specific shrunk performance
        diff_perf: dict[str, float] = {}
        for lvl in LEVEL_ORDER:
            lvl_scores = [float(a["accuracy"]) for a in attempts if a.get("level") == lvl]
            lvl_raw = sum(lvl_scores) / len(lvl_scores) if lvl_scores else PRIOR_ACCURACY_PCT
            diff_perf[lvl] = round(_shrink(lvl_raw, len(lvl_scores), PRIOR_ACCURACY_PCT), 2)

        # Topic-level performance & memory stats
        topic_perf: dict[str, dict[str, Any]] = {}
        all_intervals: list[float] = []
        stabilities: list[float] = []
        decay_rates: list[float] = []
        confidence_gaps: list[float] = []
        repeated_mistakes_units = 0

        for u in units:
            tid = str(u["topic_id"])
            lvl = str(u["level"])
            diff = int(LEVEL_META.get(lvl, {"difficulty": 3})["difficulty"])
            raw_ev = list(u.get("events") or [])
            if not raw_ev:
                continue
            parsed = [
                (date.fromisoformat(str(e[0])), float(e[1]) if e[1] is not None else None, int(e[2]) if e[2] is not None else None)
                for e in raw_ev
            ]
            st = replay_adaptive_memory(diff, parsed, as_of=ref)
            stabilities.append(st.stability_days)
            decay_rates.append(round(1.0 - st.retrievability, 4))
            if st.failed_retrievals >= 2 and st.consecutive_successes == 0:
                repeated_mistakes_units += 1

            ordered = sorted(parsed, key=lambda e: e[0])
            for prev, curr in zip(ordered, ordered[1:]):
                all_intervals.append(max(0.0, float((curr[0] - prev[0]).days)))

            last_sc = next((e[1] for e in reversed(ordered) if e[1] is not None), None)
            last_sr = next((e[2] for e in reversed(ordered) if e[2] is not None), None)
            if last_sc is not None and last_sr is not None:
                confidence_gaps.append((last_sr / 4.0) - (last_sc / 100.0))

            t_entry = topic_perf.setdefault(tid, {"scores": [], "stabilities": [], "failed_retrievals": 0})
            if u.get("best_score") is not None:
                t_entry["scores"].append(float(u["best_score"]))
            t_entry["stabilities"].append(st.stability_days)
            t_entry["failed_retrievals"] += st.failed_retrievals

        topic_summary = {
            tid: {
                "mean_best_score": round(sum(v["scores"]) / len(v["scores"]), 1) if v["scores"] else None,
                "mean_stability_days": round(sum(v["stabilities"]) / len(v["stabilities"]), 1),
                "failed_retrievals": v["failed_retrievals"],
            }
            for tid, v in topic_perf.items()
        }

        std_int = float(statistics.pstdev(all_intervals)) if len(all_intervals) >= 2 else 0.0
        raw_consistency = 1.0 / (1.0 + std_int) if all_intervals else PRIOR_CONSISTENCY
        consistency = round(_shrink(raw_consistency, len(all_intervals), PRIOR_CONSISTENCY), 3)

        mean_int = round(sum(all_intervals) / len(all_intervals), 2) if all_intervals else None
        median_int = round(float(statistics.median(all_intervals)), 2) if all_intervals else None
        est_stability = round(
            _shrink(sum(stabilities) / len(stabilities), len(stabilities), PRIOR_STABILITY_DAYS)
            if stabilities
            else PRIOR_STABILITY_DAYS,
            2,
        )
        conf_calib = round(sum(confidence_gaps) / len(confidence_gaps), 3) if confidence_gaps else 0.0
        completion_rate = round(done_plan / total_plan, 3) if total_plan > 0 else 1.0
        knowledge_decay = round(sum(decay_rates) / len(decay_rates), 3) if decay_rates else 0.50

        # Consecutive recent failed attempts across attempts
        recent_fails = 0
        for att in reversed(attempts):
            if float(att["accuracy"]) < 60.0:
                recent_fails += 1
            else:
                break

        profile: dict[str, Any] = {
            "student_id": student_id,
            "personalization_strength": alpha,
            "total_assessments": n_attempts,
            "average_retrieval_accuracy": avg_acc,
            "recent_retrieval_accuracy": recent_acc,
            "learning_consistency": consistency,
            "historical_review_intervals": {"mean_days": mean_int, "median_days": median_int},
            "estimated_memory_stability": est_stability,
            "topic_level_performance": topic_summary,
            "difficulty_specific_performance": diff_perf,
            "repeated_mistakes": {
                "consecutive_recent_failures": recent_fails,
                "units_with_repeated_lapses": repeated_mistakes_units,
            },
            "confidence_calibration": conf_calib,
            "review_completion_rate": completion_rate,
            "knowledge_decay_estimate": knowledge_decay,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        save_learner_profile(db_path, student_id, profile, profile["updated_at"])
        return profile

    @classmethod
    def get_or_compute(cls, db_path: Path, student_id: str, as_of: date | None = None) -> dict[str, Any]:
        existing = get_learner_profile(db_path, student_id)
        if existing is not None:
            return existing
        return cls.compute_and_save(db_path, student_id, as_of=as_of)


def build_personalized_explanations(
    profile: dict[str, Any],
    topic_state: dict[str, Any],
) -> list[str]:
    """Generate concrete evidence-backed explanation sentences from real learner/topic state."""
    reasons: list[str] = []
    days_since = int(round(float(topic_state.get("days_since_last_review") or 0)))
    review_count = int(topic_state.get("review_count") or 0)
    failed = int(topic_state.get("failed_retrievals") or 0)
    consec = int(topic_state.get("consecutive_successes") or 0)
    last_spacing = topic_state.get("last_spacing_days")

    if review_count == 0:
        reasons.append("No review history recorded yet for this topic; using conservative population defaults.")
        return reasons

    if days_since >= 2:
        reasons.append(f"This topic has not been reviewed for {days_since} days.")
    if last_spacing is not None and float(last_spacing) == 0.0 and review_count >= 2:
        reasons.append("Your reviews were concentrated on the same day.")

    recent_acc = float(profile.get("recent_retrieval_accuracy") or 70.0)
    avg_acc = float(profile.get("average_retrieval_accuracy") or 70.0)
    if profile.get("total_assessments", 0) >= 2:
        if recent_acc >= avg_acc + 4.0:
            reasons.append("Your recent quiz performance improved.")
        elif recent_acc <= avg_acc - 4.0:
            reasons.append("Your recent quiz performance dipped compared to your earlier average.")

    if failed >= 2 and consec == 0:
        reasons.append("Your recent attempts showed repeated mistakes.")

    calib = float(profile.get("confidence_calibration") or 0.0)
    if calib >= 0.15:
        reasons.append("Your self-confidence ratings have been higher than your quiz scores.")

    if not reasons:
        reasons.append(f"Based on {review_count} recorded review(s) and estimated stability of {topic_state.get('stability_days', 8.0)} days.")
    return reasons
