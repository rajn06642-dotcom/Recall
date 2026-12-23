"""Shared feature engineering module used by BOTH training (`ml/`) and live serving (`ml_service.py`).

Guarantees identical feature definitions, ordering, normalization, missing-value
indicators, and data types between offline training and online prediction.

Strict Anti-Leakage Rule:
Every feature is computed SOLELY from events strictly BEFORE the target
assessment (`event_date < target_date` or prior chronological checkpoints).
Unavailable live behavioral signals (e.g., hint rate, response time) are
never fabricated; explicit `has_*` indicators are emitted alongside 0.0 defaults.
"""

from __future__ import annotations

import math
import statistics
from datetime import date, timedelta
from typing import Any, Sequence

from app.services.retention import (
    compute_retention,
    replay_adaptive_memory,
)

# Preserved 8 baseline features (exact order for existing model.joblib compatibility)
BASELINE_FEATURES: list[str] = [
    "days_since_last_review",
    "review_count",
    "mean_interval_days",
    "last_quiz_score",
    "quiz_score_trend",
    "difficulty",
    "self_rating_minus_score",
    "cramming_flag",
]

# Extended candidate features across Temporal, Performance, Memory, Behavioral, Difficulty
CANDIDATE_FEATURES: list[str] = [
    *BASELINE_FEATURES,
    # Temporal
    "prev_interval_days",
    "median_interval_days",
    "std_interval_days",
    "spacing_ratio",
    "reviews_last_7d",
    "reviews_last_30d",
    # Performance
    "mean_quiz_score",
    "rolling_quiz_avg_3",
    "quiz_score_std",
    "consecutive_successes",
    "failed_attempts",
    "first_attempt_accuracy",
    "has_quiz_history",
    # Memory
    "prev_stability_days",
    "pre_event_predicted_recall",
    "historical_forgetting_rate",
    "retrieval_success_rate",
    # Behavioral
    "recent_cramming_intensity",
    "study_consistency",
    "has_self_rating",
    "hint_usage_rate",
    "has_hint_data",
    "mean_response_time_s",
    "has_response_time",
    # Difficulty
    "historical_question_difficulty",
    "has_question_difficulty",
    "learner_topic_performance",
]


def _parse_date(val: date | str) -> date:
    return date.fromisoformat(val) if isinstance(val, str) else val


def extract_features_before_event(
    difficulty: int,
    prior_events: Sequence[tuple[date | str, float | None, int | None]],
    days_since_last_review: float,
    *,
    as_of: date | None = None,
    hint_rates: Sequence[float] | None = None,
    response_times_s: Sequence[float] | None = None,
    question_difficulties: Sequence[float] | None = None,
) -> dict[str, float]:
    """Compute baseline + candidate features strictly from `prior_events`.

    Args:
        difficulty: Topic/level difficulty in 1..5.
        prior_events: Chronological or unsorted `(event_date, quiz_score_pct_or_None, self_rating_or_None)`
            occurring BEFORE the target assessment.
        days_since_last_review: Non-negative days elapsed since the most recent prior event.
        as_of: Reference date for rolling windows (`reviews_last_7d`, `reviews_last_30d`).
        hint_rates: Optional observed prior hint rates in [0, 1]. Never fabricated if None/empty.
        response_times_s: Optional observed prior mean response times in seconds. Never fabricated.
        question_difficulties: Optional observed prior question difficulties in 1..5.
    """
    parsed = [
        (_parse_date(e[0]), float(e[1]) if e[1] is not None else None, int(e[2]) if e[2] is not None else None)
        for e in prior_events
    ]
    if as_of is not None:
        parsed = [event for event in parsed if event[0] <= as_of]
    ordered = sorted(parsed, key=lambda item: item[0])
    review_count = len(ordered)
    safe_days_since = float(max(0.0, days_since_last_review))
    ref_date = as_of or date.today()
    if ordered and as_of is None:
        last = ordered[-1][0]
        ref_date = last + timedelta(days=int(min(safe_days_since, (date.max - last).days)))

    # Inter-review intervals (strictly between prior events)
    intervals: list[float] = [
        max(0.0, float((curr[0] - prev[0]).days))
        for prev, curr in zip(ordered, ordered[1:])
    ]
    mean_interval = sum(intervals) / len(intervals) if intervals else max(1.0, safe_days_since)
    prev_interval = intervals[-1] if intervals else max(1.0, safe_days_since)
    median_interval = float(statistics.median(intervals)) if intervals else mean_interval
    std_interval = float(statistics.pstdev(intervals)) if len(intervals) >= 2 else 0.0
    spacing_ratio = safe_days_since / max(1.0, mean_interval)

    reviews_last_7d = float(sum(1 for d, _, _ in ordered if 0 <= (ref_date - d).days <= 7))
    reviews_last_30d = float(sum(1 for d, _, _ in ordered if 0 <= (ref_date - d).days <= 30))

    cramming_flag = 1.0 if any(gap <= 1.0 for gap in intervals) else 0.0
    recent_gaps = intervals[-3:]
    recent_cramming_intensity = (
        sum(1 for g in recent_gaps if g <= 1.0) / len(recent_gaps) if recent_gaps else 0.0
    )
    study_consistency = 1.0 / (1.0 + std_interval)

    # Quiz performance features (distinguishing missing from 0.0!)
    quiz_scores = [max(0.0, min(1.0, sc / 100.0)) for _, sc, _ in ordered if sc is not None]
    has_quiz_history = 1.0 if quiz_scores else 0.0
    last_quiz_score = quiz_scores[-1] if quiz_scores else 0.70
    mean_quiz_score = sum(quiz_scores) / len(quiz_scores) if quiz_scores else 0.70
    rolling_quiz_avg_3 = sum(quiz_scores[-3:]) / len(quiz_scores[-3:]) if quiz_scores else 0.70
    quiz_score_trend = (quiz_scores[-1] - quiz_scores[-2]) if len(quiz_scores) >= 2 else 0.0
    quiz_score_std = float(statistics.pstdev(quiz_scores)) if len(quiz_scores) >= 2 else 0.0
    first_attempt_accuracy = quiz_scores[0] if quiz_scores else 0.70

    # Self-rating & confidence gap
    ratings = [r / 4.0 for _, _, r in ordered if r is not None]
    has_self_rating = 1.0 if ratings else 0.0
    self_rating_minus_score = (ratings[-1] - last_quiz_score) if ratings else 0.0

    # Memory state from prior events only
    mem_state = replay_adaptive_memory(
        difficulty=int(difficulty),
        events=ordered,
        as_of=ordered[-1][0] if ordered else ref_date,
    )
    prev_stability_days = float(mem_state.stability_days)
    pre_event_predicted_recall = float(compute_retention(safe_days_since, prev_stability_days))
    retrieval_success_rate = (
        mem_state.successful_retrievals / mem_state.review_count
        if mem_state.review_count > 0
        else 0.5
    )

    # Optional behavioral / question-level telemetry (never fabricated!)
    valid_hints = [float(h) for h in (hint_rates or []) if h is not None and math.isfinite(float(h))]
    has_hint_data = 1.0 if valid_hints else 0.0
    hint_usage_rate = sum(valid_hints) / len(valid_hints) if valid_hints else 0.0

    valid_rt = [float(t) for t in (response_times_s or []) if t is not None and math.isfinite(float(t)) and t >= 0]
    has_response_time = 1.0 if valid_rt else 0.0
    mean_response_time_s = sum(valid_rt) / len(valid_rt) if valid_rt else 0.0

    valid_qd = [float(q) for q in (question_difficulties or []) if q is not None and math.isfinite(float(q))]
    has_question_difficulty = 1.0 if valid_qd else 0.0
    historical_question_difficulty = sum(valid_qd) / len(valid_qd) if valid_qd else float(difficulty)

    expected_diff_baseline = max(0.25, 0.85 - 0.10 * float(difficulty))
    learner_topic_performance = mean_quiz_score - expected_diff_baseline

    return {
        # 8 Baseline features
        "days_since_last_review": safe_days_since,
        "review_count": float(review_count),
        "mean_interval_days": float(round(mean_interval, 4)),
        "last_quiz_score": float(round(last_quiz_score, 4)),
        "quiz_score_trend": float(round(quiz_score_trend, 4)),
        "difficulty": float(difficulty),
        "self_rating_minus_score": float(round(self_rating_minus_score, 4)),
        "cramming_flag": float(cramming_flag),
        # Extended Temporal
        "prev_interval_days": float(round(prev_interval, 4)),
        "median_interval_days": float(round(median_interval, 4)),
        "std_interval_days": float(round(std_interval, 4)),
        "spacing_ratio": float(round(spacing_ratio, 4)),
        "reviews_last_7d": reviews_last_7d,
        "reviews_last_30d": reviews_last_30d,
        # Extended Performance
        "mean_quiz_score": float(round(mean_quiz_score, 4)),
        "rolling_quiz_avg_3": float(round(rolling_quiz_avg_3, 4)),
        "quiz_score_std": float(round(quiz_score_std, 4)),
        "consecutive_successes": float(mem_state.consecutive_successes),
        "failed_attempts": float(mem_state.failed_retrievals),
        "first_attempt_accuracy": float(round(first_attempt_accuracy, 4)),
        "has_quiz_history": has_quiz_history,
        # Extended Memory
        "prev_stability_days": float(round(prev_stability_days, 4)),
        "pre_event_predicted_recall": float(round(pre_event_predicted_recall, 4)),
        "historical_forgetting_rate": float(mem_state.historical_forgetting_rate),
        "retrieval_success_rate": float(round(retrieval_success_rate, 4)),
        # Extended Behavioral
        "recent_cramming_intensity": float(round(recent_cramming_intensity, 4)),
        "study_consistency": float(round(study_consistency, 4)),
        "has_self_rating": has_self_rating,
        "hint_usage_rate": float(round(hint_usage_rate, 4)),
        "has_hint_data": has_hint_data,
        "mean_response_time_s": float(round(mean_response_time_s, 4)),
        "has_response_time": has_response_time,
        # Extended Difficulty
        "historical_question_difficulty": float(round(historical_question_difficulty, 4)),
        "has_question_difficulty": has_question_difficulty,
        "learner_topic_performance": float(round(learner_topic_performance, 4)),
    }


def extract_baseline_features(
    difficulty: int,
    prior_events: Sequence[tuple[date | str, float | None, int | None]],
    days_since_last_review: float,
) -> dict[str, float]:
    """Return strictly the 8 baseline features in canonical order."""
    full = extract_features_before_event(difficulty, prior_events, days_since_last_review)
    return {col: float(full[col]) for col in BASELINE_FEATURES}


def to_ordered_vector(feature_dict: dict[str, float], columns: Sequence[str] = CANDIDATE_FEATURES) -> list[float]:
    """Return an ordered float vector matching `columns`."""
    return [float(feature_dict[col]) for col in columns]
