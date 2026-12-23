"""Adaptive knowledge retention engine (pure Python, zero LLM calls).

Provides two forgetting-curve models sharing a unified replay & evaluation interface:
1. Baseline Exponential (Ebbinghaus):
       R(t, S) = exp(-t / S)
   Threshold crossing:
       t* = -S * ln(threshold)

2. Candidate Power-Law (FSRS-inspired, custom heuristic coefficients):
       R(t, S) = (1 + F * t / S)^(-w)
   with w = 0.5 and F = 19/81 (~0.234568) so R(S, S) = 0.90.
   Threshold crossing:
       t* = (S / F) * (threshold^(-1/w) - 1)

NOTE: The power-law curve and stability update rules are FSRS-inspired custom
heuristics calibrated for this MVP—they are NOT fitted FSRS-4.5/FSRS-5 weights.

Risk tiers (fixed cutoffs):
    - Critical: R < 0.50
    - At Risk:  0.50 <= R < 0.70
    - Stable:   0.70 <= R <= 0.85
    - Mastered: R > 0.85
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.schemas import RiskTier

RETENTION_ENGINE_VERSION = "adaptive-v2.0"

ModelType = Literal["exponential", "power_law"]
PointType = Literal["observed_quiz", "estimated_historical", "predicted_future"]

# Risk tier ordering helper (lower index = higher urgency)
RISK_PRIORITY: dict[RiskTier, int] = {
    "Critical": 0,
    "At Risk": 1,
    "Stable": 2,
    "Mastered": 3,
}

# Power-law constants: F = (0.9^(-2) - 1) = 19/81 so R(S, S) = 0.90 when w = 0.5
POWER_LAW_DECAY_EXPONENT = 0.5
POWER_LAW_SCALE_FACTOR = (0.9 ** (-1.0 / POWER_LAW_DECAY_EXPONENT)) - 1.0  # 19/81


@dataclass(frozen=True)
class RetentionParams:
    """Parameterized heuristic constants for memory decay and stability."""

    model_version: str = RETENTION_ENGINE_VERSION
    model_type: ModelType = "exponential"
    default_initial_stability: float = 8.0
    min_stability_days: float = 1.0
    max_stability_days: float = 180.0
    target_threshold: float = 0.70
    # Difficulty adjustment: diff=1 -> +16% S0, diff=3 -> 0%, diff=5 -> -16% S0
    difficulty_step: float = 0.08
    # Plain revision multiplier when no quiz score or self-rating is provided
    base_revision_growth: float = 1.65
    # Quiz score multiplier mapping: score=0% -> 0.70x, score=100% -> 2.20x
    quiz_min_multiplier: float = 0.70
    quiz_max_multiplier: float = 2.20
    # Extra spacing bonus per completed prior review (capped at max_revision_bonus)
    revision_count_bonus_step: float = 0.06
    max_revision_count_bonus: float = 0.30
    # Same-day cramming dampening & lapse threshold
    same_day_max_multiplier: float = 1.05
    pass_score_threshold_pct: float = 60.0


DEFAULT_PARAMS = RetentionParams()


@dataclass(frozen=True)
class AdaptiveMemoryState:
    """Complete learner-topic memory state derived from chronological event replay."""

    topic_difficulty: int
    stability_days: float
    retrievability: float
    immediate_recall: float
    review_count: int
    successful_retrievals: int
    failed_retrievals: int
    consecutive_successes: int
    days_since_last_review: float
    last_spacing_days: float | None
    mean_spacing_days: float | None
    last_quiz_score_pct: float | None
    last_self_rating: int | None
    historical_forgetting_rate: float
    last_review_date: date | None
    forgetting_window_date: date
    risk_tier: RiskTier
    model_type: ModelType
    model_version: str


def compute_retention(days_elapsed: float, stability_days: float) -> float:
    """Compute Ebbinghaus exponential retention R(t) = exp(-t / S)."""
    if stability_days <= 0 or not math.isfinite(stability_days):
        raise ValueError("stability_days must be strictly positive and finite.")
    t = max(0.0, float(days_elapsed))
    if not math.isfinite(t):
        return 0.0
    val = math.exp(-t / float(stability_days))
    return max(0.0, min(1.0, float(val)))


def compute_power_law_retention(
    days_elapsed: float,
    stability_days: float,
    decay_exponent: float = POWER_LAW_DECAY_EXPONENT,
    scale_factor: float = POWER_LAW_SCALE_FACTOR,
) -> float:
    """Compute FSRS-inspired power-law retention R(t) = (1 + F * t / S)^(-w)."""
    if stability_days <= 0 or not math.isfinite(stability_days):
        raise ValueError("stability_days must be strictly positive and finite.")
    if decay_exponent <= 0 or scale_factor <= 0:
        raise ValueError("decay_exponent and scale_factor must be strictly positive.")
    t = max(0.0, float(days_elapsed))
    if not math.isfinite(t):
        return 0.0
    val = (1.0 + scale_factor * (t / float(stability_days))) ** (-decay_exponent)
    return max(0.0, min(1.0, float(val)))


def compute_model_retention(
    days_elapsed: float,
    stability_days: float,
    model_type: ModelType = "exponential",
) -> float:
    """Dispatch retention calculation to the selected forgetting model."""
    if model_type == "power_law":
        return compute_power_law_retention(days_elapsed, stability_days)
    return compute_retention(days_elapsed, stability_days)


def classify_risk(retention: float) -> RiskTier:
    """Classify recall probability into a discrete risk tier.

    Fixed boundaries:
        - Critical: R < 0.50
        - At Risk:  0.50 <= R < 0.70
        - Stable:   0.70 <= R <= 0.85
        - Mastered: R > 0.85
    """
    if retention < 0.50:
        return "Critical"
    if retention < 0.70:
        return "At Risk"
    if retention <= 0.85:
        return "Stable"
    return "Mastered"


def days_until_threshold(
    stability_days: float,
    threshold: float = DEFAULT_PARAMS.target_threshold,
    model_type: ModelType = "exponential",
) -> float:
    """Days after last review until R(t) drops to `threshold` under the chosen model."""
    if stability_days <= 0 or not math.isfinite(stability_days):
        raise ValueError("stability_days must be strictly positive and finite.")
    if not (0.0 < threshold < 1.0):
        raise ValueError("threshold must be strictly between 0 and 1.")
    if model_type == "power_law":
        return (float(stability_days) / POWER_LAW_SCALE_FACTOR) * (
            float(threshold) ** (-1.0 / POWER_LAW_DECAY_EXPONENT) - 1.0
        )
    return -float(stability_days) * math.log(float(threshold))


def project_recall(initial: float, days: float, stability: float, model_type: ModelType = "exponential") -> float:
    """Decay from the estimated recall immediately after the last review."""
    return round(initial * compute_model_retention(days, stability, model_type=model_type), 4)


def compute_forgetting_window(
    last_revision_date: date,
    stability_days: float,
    threshold: float = DEFAULT_PARAMS.target_threshold,
    model_type: ModelType = "exponential",
    immediate_recall: float = 1.0,
) -> date:
    """First daily observation at or below the target recall."""
    if not 0 < threshold < 1 or not 0 <= immediate_recall <= 1:
        raise ValueError("Invalid threshold or immediate recall.")
    if immediate_recall <= threshold:
        return last_revision_date
    offset = days_until_threshold(stability_days, threshold / immediate_recall, model_type)
    limit = min(36500, (date.max - last_revision_date).days)
    return last_revision_date + timedelta(days=math.ceil(min(limit, offset)))


def format_forgetting_window(window_date: date, today: date | None = None) -> str:
    """Format a forgetting-window date for UI display.

    - Past dates:   "Overdue by N days" (or "Overdue by 1 day")
    - Future/today: ISO date string (YYYY-MM-DD)
    """
    ref = today or date.today()
    days_overdue = (ref - window_date).days
    if days_overdue > 0:
        unit = "day" if days_overdue == 1 else "days"
        return f"Overdue by {days_overdue} {unit}"
    return window_date.isoformat()


def initial_stability_for_difficulty(
    difficulty: int,
    params: RetentionParams = DEFAULT_PARAMS,
) -> float:
    """Compute starting stability S0 based on intrinsic topic difficulty (1-5)."""
    if not (1 <= difficulty <= 5):
        raise ValueError("difficulty must be between 1 and 5.")
    factor = 1.0 + (3 - difficulty) * params.difficulty_step
    return _clamp_stability(params.default_initial_stability * factor, params)


def _immediate_recall_after_event(
    quiz_score_pct: float | None,
    self_rating: int | None,
) -> float:
    """Immediate retrievability right after an event (0% quiz never resets to 100%)."""
    if quiz_score_pct is not None:
        score_norm = max(0.0, min(1.0, float(quiz_score_pct) / 100.0))
        if score_norm < 0.60:
            # Failed quiz: scale linearly from 0.10 (at 0%) to 0.64 (just under 60%)
            return round(0.10 + 0.90 * score_norm, 4)
        return round(0.35 + 0.65 * score_norm, 4)
    if self_rating is not None:
        rating_recall = {1: 0.45, 2: 0.70, 3: 0.88, 4: 0.96}
        return rating_recall[int(self_rating)]
    return 0.92


def update_stability(
    current_stability: float,
    difficulty: int,
    quiz_score_pct: float | None = None,
    self_rating: int | None = None,
    review_count: int = 1,
    params: RetentionParams = DEFAULT_PARAMS,
    gap_days: float | None = None,
    consecutive_successes: int = 0,
) -> float:
    """Update memory stability S after a revision session or quiz.

    Preserves calibrated baseline behavior while supporting:
    - Diminishing returns for same-day cramming (`gap_days < 1`)
    - Spacing bonus when strong performance occurs after meaningful spacing (`gap_days >= 2`)
    - Diminishing repetition bonus via logarithmic saturation
    - Gentle stability decay after long gaps (`gap_days > 2 * current_stability`)
    """
    if current_stability <= 0 or not math.isfinite(current_stability):
        raise ValueError("current_stability must be strictly positive and finite.")
    if not (1 <= difficulty <= 5):
        raise ValueError("difficulty must be between 1 and 5.")

    # Harder topics grow slower (1 -> 1.12, 3 -> 1.00, 5 -> 0.88)
    difficulty_factor = 1.0 + (3 - difficulty) * (params.difficulty_step * 0.75)

    # Repetition bonus with diminishing returns (matches +6%/step up to +30% cap)
    prior_reviews = max(0, int(review_count) - 1)
    rep_bonus = 1.0 + min(
        params.max_revision_count_bonus,
        prior_reviews * params.revision_count_bonus_step,
    )

    if quiz_score_pct is not None:
        if not (0.0 <= quiz_score_pct <= 100.0):
            raise ValueError("quiz_score_pct must be between 0 and 100.")
        normalized = quiz_score_pct / 100.0
        perf_multiplier = params.quiz_min_multiplier + normalized * (
            params.quiz_max_multiplier - params.quiz_min_multiplier
        )
        is_success = quiz_score_pct >= params.pass_score_threshold_pct
    elif self_rating is not None:
        if not (1 <= self_rating <= 4):
            raise ValueError("self_rating must be between 1 and 4.")
        rating_map = {1: 0.85, 2: 1.25, 3: 1.65, 4: 2.00}
        perf_multiplier = rating_map[self_rating]
        is_success = self_rating >= 3
    else:
        perf_multiplier = params.base_revision_growth
        is_success = True

    effective_s = float(current_stability)

    if gap_days is not None:
        safe_gap = max(0.0, float(gap_days))
        if safe_gap < 1.0:
            # Same-day cramming: damp stability growth so rapid repeats cannot inflate mastery,
            # while never shrinking stability on a passing same-day quiz.
            if perf_multiplier > 1.0:
                perf_multiplier = min(
                    params.same_day_max_multiplier,
                    1.0 + (perf_multiplier - 1.0) * 0.08,
                )
                difficulty_factor = 1.0
            else:
                difficulty_factor = min(1.0, difficulty_factor)
            rep_bonus = 1.0
        else:
            # Long lapse (> 2 * stability) weakens prior trace slightly before updating
            if safe_gap > 2.0 * effective_s:
                lapse_penalty = max(0.60, 1.0 - 0.12 * min(3.0, (safe_gap / effective_s) - 2.0))
                effective_s *= lapse_penalty
            # Meaningful spacing (>= 2 days) with successful retrieval earns an extra spacing boost
            if is_success and safe_gap >= 2.0:
                spacing_ratio = min(1.0, math.log1p(safe_gap) / math.log1p(14.0))
                streak_factor = 1.0 + min(0.12, consecutive_successes * 0.03)
                rep_bonus *= (1.0 + 0.15 * spacing_ratio) * streak_factor

    new_s = effective_s * perf_multiplier * difficulty_factor * rep_bonus
    return _clamp_stability(new_s, params)


def replay_adaptive_memory(
    difficulty: int,
    events: list[tuple[date, float | None, int | None]],
    as_of: date | None = None,
    params: RetentionParams = DEFAULT_PARAMS,
) -> AdaptiveMemoryState:
    """Deterministically replay chronological events up to `as_of` into AdaptiveMemoryState."""
    if not (1 <= difficulty <= 5):
        raise ValueError("difficulty must be between 1 and 5.")
    ref_date = as_of or date.today()
    model_type = params.model_type

    # Future-dated events must NEVER influence historical/current predictions
    valid_events = [
        (idx, ev_date, sc, sr)
        for idx, (ev_date, sc, sr) in enumerate(events)
        if ev_date <= ref_date
    ]
    valid_events.sort(key=lambda item: (item[1], item[0]))

    stability = initial_stability_for_difficulty(difficulty, params)
    if not valid_events:
        fw_date = ref_date
        return AdaptiveMemoryState(
            topic_difficulty=difficulty,
            stability_days=stability,
            retrievability=0.50,
            immediate_recall=0.50,
            review_count=0,
            successful_retrievals=0,
            failed_retrievals=0,
            consecutive_successes=0,
            days_since_last_review=0.0,
            last_spacing_days=None,
            mean_spacing_days=None,
            last_quiz_score_pct=None,
            last_self_rating=None,
            historical_forgetting_rate=0.0,
            last_review_date=None,
            forgetting_window_date=fw_date,
            risk_tier=classify_risk(0.50),
            model_type=model_type,
            model_version=params.model_version,
        )

    successful = 0
    failed = 0
    consecutive = 0
    spacings: list[float] = []
    last_quiz_score: float | None = None
    last_self_rating: int | None = None
    last_date: date | None = None
    immediate_recall = 1.0

    for step_idx, (_, ev_date, quiz_score, self_rating) in enumerate(valid_events, start=1):
        gap = float((ev_date - last_date).days) if last_date is not None else None
        if gap is not None:
            spacings.append(max(0.0, gap))

        # Track retrieval outcome cleanly (distinguishing None from 0.0!)
        if quiz_score is not None:
            last_quiz_score = float(quiz_score)
            passed = quiz_score >= params.pass_score_threshold_pct
        elif self_rating is not None:
            last_self_rating = int(self_rating)
            passed = self_rating >= 2
        else:
            passed = True

        if self_rating is not None:
            last_self_rating = int(self_rating)

        if passed:
            successful += 1
            consecutive += 1
        else:
            failed += 1
            consecutive = 0

        stability = update_stability(
            stability,
            difficulty,
            quiz_score_pct=quiz_score,
            self_rating=self_rating,
            review_count=step_idx,
            params=params,
            gap_days=gap,
            consecutive_successes=max(0, consecutive - 1),
        )
        immediate_recall = _immediate_recall_after_event(quiz_score, self_rating)
        last_date = ev_date

    assert last_date is not None
    days_elapsed = max(0.0, float((ref_date - last_date).days))
    retrievability = project_recall(immediate_recall, days_elapsed, stability, model_type)
    fw_date = compute_forgetting_window(
        last_date, stability, params.target_threshold, model_type, immediate_recall
    )
    total_reviews = len(valid_events)
    return AdaptiveMemoryState(
        topic_difficulty=difficulty,
        stability_days=stability,
        retrievability=retrievability,
        immediate_recall=immediate_recall,
        review_count=total_reviews,
        successful_retrievals=successful,
        failed_retrievals=failed,
        consecutive_successes=consecutive,
        days_since_last_review=days_elapsed,
        last_spacing_days=spacings[-1] if spacings else None,
        mean_spacing_days=round(sum(spacings) / len(spacings), 2) if spacings else None,
        last_quiz_score_pct=last_quiz_score,
        last_self_rating=last_self_rating,
        historical_forgetting_rate=round(failed / total_reviews, 4),
        last_review_date=last_date,
        forgetting_window_date=fw_date,
        risk_tier=classify_risk(retrievability),
        model_type=model_type,
        model_version=params.model_version,
    )


def recompute_topic_stability(
    difficulty: int,
    events: list[tuple[date, float | None, int | None]],
    params: RetentionParams = DEFAULT_PARAMS,
    as_of: date | None = None,
) -> tuple[float, date | None]:
    """Replay chronological review/quiz events to derive current stability S."""
    if not events:
        return initial_stability_for_difficulty(difficulty, params), None
    # When as_of is not provided, replay up to the latest event date in `events`
    # so historical callers passing future-relative test dates still replay all provided events.
    cutoff = as_of or max(e[0] for e in events)
    state = replay_adaptive_memory(difficulty, events, as_of=cutoff, params=params)
    return state.stability_days, state.last_review_date


def build_forgetting_curve(
    last_revision_date: date,
    stability_days: float,
    past_days: int = 14,
    future_days: int = 21,
    events: list[tuple[date, float | None, int | None]] | None = None,
    difficulty: int = 3,
    model_type: ModelType = "exponential",
    params: RetentionParams = DEFAULT_PARAMS,
) -> list[dict[str, object]]:
    """Build daily forgetting curve points from actual event reconstruction + future projection.

    Distinguishes:
    - `observed_quiz`: day with an observed quiz outcome
    - `estimated_historical`: past day reconstructed from chronological event replay
    - `predicted_future`: future projection beyond `last_revision_date`
    """
    points: list[dict[str, object]] = []
    if events is not None:
        valid = [e for e in events if e[0] <= last_revision_date]
        quiz_by_day: dict[date, float] = {}
        for ev_date, sc, _ in sorted(valid, key=lambda e: e[0]):
            if sc is not None:
                quiz_by_day[ev_date] = round(max(0.0, min(1.0, float(sc) / 100.0)), 4)

        first_event_date = min((e[0] for e in valid), default=last_revision_date)
        eff_params = RetentionParams(
            model_version=params.model_version,
            model_type=model_type,
            default_initial_stability=params.default_initial_stability,
            min_stability_days=params.min_stability_days,
            max_stability_days=params.max_stability_days,
            target_threshold=params.target_threshold,
        )
        latest_state = replay_adaptive_memory(difficulty, valid, as_of=last_revision_date, params=eff_params)
        proj_s = latest_state.stability_days

        for offset in range(-past_days, future_days + 1):
            d = last_revision_date + timedelta(days=offset)
            if offset <= 0:
                if d < first_event_date:
                    r = 0.0
                    pt_type: PointType = "estimated_historical"
                else:
                    day_state = replay_adaptive_memory(difficulty, valid, as_of=d, params=eff_params)
                    r = day_state.retrievability
                    pt_type = "observed_quiz" if d in quiz_by_day else "estimated_historical"
                points.append(
                    {
                        "date": d,
                        "offset_days": offset,
                        "retention": r,
                        "segment": "past",
                        "point_type": pt_type,
                        "observed_quiz_score": quiz_by_day.get(d),
                    }
                )
            else:
                r = project_recall(
                    latest_state.immediate_recall, latest_state.days_since_last_review + offset, proj_s, model_type
                )
                points.append(
                    {
                        "date": d,
                        "offset_days": offset,
                        "retention": round(r, 4),
                        "segment": "projection",
                        "point_type": "predicted_future",
                        "observed_quiz_score": None,
                    }
                )
        return points

    # Simple projection fallback when only (last_revision_date, stability_days) are passed
    for offset in range(-past_days, future_days + 1):
        d = last_revision_date + timedelta(days=offset)
        if offset < 0:
            r = 0.0
            segment = "past"
            pt_type = "estimated_historical"
        else:
            r = compute_model_retention(float(offset), stability_days, model_type=model_type)
            segment = "projection"
            pt_type = "predicted_future"
        points.append(
            {
                "date": d,
                "offset_days": offset,
                "retention": round(r, 4),
                "segment": segment,
                "point_type": pt_type,
                "observed_quiz_score": None,
            }
        )
    return points


def _clamp_stability(value: float, params: RetentionParams) -> float:
    """Keep stability within sensible positive bounds."""
    return round(max(params.min_stability_days, min(params.max_stability_days, value)), 3)
