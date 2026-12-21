"""Heuristic knowledge retention engine (pure Python, zero LLM calls).

Mathematical model:
    R(t) = exp(-t / S)
where:
    - R(t): predicted recall probability in (0, 1]
    - t:    elapsed days since the last study/revision/quiz event (>= 0)
    - S:    memory stability in days (higher S = slower forgetting)

Risk tiers (fixed cutoffs):
    - Critical: R < 0.50
    - At Risk:  0.50 <= R < 0.70
    - Stable:   0.70 <= R <= 0.85
    - Mastered: R > 0.85

Forgetting window:
    Date when R(t) crosses `threshold` (default 0.70):
        t_cross = -S * ln(threshold)
        forgetting_window_date = last_revision_date + t_cross days

Stability update rule (calibrated, transparent, parameterized heuristic):
    - Starts from a larger base stability (S0 = 8.0 days for difficulty 3).
    - Each subsequent review adjusts S using:
        * A repetition-count spacing bonus (+6% per prior review, capped at +30%)
        * A difficulty factor (harder topics 1-5 grow slightly slower)
        * A quiz score or self-rating multiplier (strong quizzes boost S faster;
          weak quizzes still lower S gently instead of collapsing recall overnight)
    NOTE: These coefficients are heuristics for the MVP, not fitted on real
    longitudinal learner logs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

from app.schemas import RiskTier

# Risk tier ordering helper (lower index = higher urgency)
RISK_PRIORITY: dict[RiskTier, int] = {
    "Critical": 0,
    "At Risk": 1,
    "Stable": 2,
    "Mastered": 3,
}


@dataclass(frozen=True)
class RetentionParams:
    """Parameterized heuristic constants for memory decay and stability."""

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


DEFAULT_PARAMS = RetentionParams()


def compute_retention(days_elapsed: float, stability_days: float) -> float:
    """Compute Ebbinghaus retention R(t) = exp(-t / S).

    Args:
        days_elapsed: Days since the most recent review (clamped at >= 0).
        stability_days: Memory stability S in days (must be > 0).

    Returns:
        Recall probability between 0.0 and 1.0.
    """
    if stability_days <= 0:
        raise ValueError("stability_days must be strictly positive.")
    t = max(0.0, float(days_elapsed))
    return float(math.exp(-t / float(stability_days)))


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
) -> float:
    """Days after last review until R(t) drops to `threshold`."""
    if stability_days <= 0:
        raise ValueError("stability_days must be strictly positive.")
    if not (0.0 < threshold < 1.0):
        raise ValueError("threshold must be strictly between 0 and 1.")
    return -float(stability_days) * math.log(float(threshold))


def compute_forgetting_window(
    last_revision_date: date,
    stability_days: float,
    threshold: float = DEFAULT_PARAMS.target_threshold,
) -> date:
    """Return the calendar date when R(t) crosses `threshold`."""
    offset_days = days_until_threshold(stability_days, threshold)
    return last_revision_date + timedelta(days=round(offset_days))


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


def update_stability(
    current_stability: float,
    difficulty: int,
    quiz_score_pct: float | None = None,
    self_rating: int | None = None,
    review_count: int = 1,
    params: RetentionParams = DEFAULT_PARAMS,
) -> float:
    """Update memory stability S after a revision session or quiz.

    Rules:
    - Difficulty factor scales growth modestly downward for harder topics (1 easiest, 5 hardest).
    - Repetition bonus rewards accumulated reviews (+6% per prior review, capped at +30%).
    - Quiz score (0-100) drives the multiplier from 0.70x to 2.20x.
    - Without a quiz score, self_rating (1-4) maps to 0.85x, 1.25x, 1.65x, 2.00x.
    - Result is clamped to [min_stability_days, max_stability_days].
    """
    if current_stability <= 0:
        raise ValueError("current_stability must be strictly positive.")
    if not (1 <= difficulty <= 5):
        raise ValueError("difficulty must be between 1 and 5.")

    # Gentle difficulty scaling: 1 -> 1.12, 3 -> 1.00, 5 -> 0.88
    difficulty_factor = 1.0 + (3 - difficulty) * (params.difficulty_step * 0.75)

    # Spacing bonus from prior completed reviews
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
    elif self_rating is not None:
        if not (1 <= self_rating <= 4):
            raise ValueError("self_rating must be between 1 and 4.")
        rating_map = {1: 0.85, 2: 1.25, 3: 1.65, 4: 2.00}
        perf_multiplier = rating_map[self_rating]
    else:
        perf_multiplier = params.base_revision_growth

    new_s = current_stability * perf_multiplier * difficulty_factor * rep_bonus
    return _clamp_stability(new_s, params)


def recompute_topic_stability(
    difficulty: int,
    events: list[tuple[date, float | None, int | None]],
    params: RetentionParams = DEFAULT_PARAMS,
) -> tuple[float, date | None]:
    """Replay chronological review/quiz events to derive current stability S.

    Args:
        difficulty: Topic difficulty (1-5).
        events: List of (event_date, quiz_score_pct_or_None, self_rating_or_None).
        params: Heuristic retention parameters.

    Returns:
        Tuple of (current_stability_days, last_revision_date).
    """
    stability = initial_stability_for_difficulty(difficulty, params)
    if not events:
        return stability, None

    ordered = sorted(events, key=lambda e: e[0])
    last_date = ordered[0][0]
    first_score = ordered[0][1]
    if first_score is not None:
        stability = update_stability(
            stability, difficulty, quiz_score_pct=first_score, review_count=1, params=params
        )

    for idx, (event_date, quiz_score, self_rating) in enumerate(ordered[1:], start=2):
        stability = update_stability(
            stability,
            difficulty,
            quiz_score_pct=quiz_score,
            self_rating=self_rating,
            review_count=idx,
            params=params,
        )
        last_date = event_date

    return stability, last_date


def build_forgetting_curve(
    last_revision_date: date,
    stability_days: float,
    past_days: int = 14,
    future_days: int = 21,
) -> list[dict[str, object]]:
    """Build daily (date, days_from_last_review, retention) points for plotting."""
    points: list[dict[str, object]] = []
    for offset in range(-past_days, future_days + 1):
        d = last_revision_date + timedelta(days=offset)
        if offset < 0:
            prior_s = max(1.0, stability_days * 0.65)
            t = past_days + offset
            r = compute_retention(t, prior_s)
            segment = "past"
        else:
            r = compute_retention(offset, stability_days)
            segment = "projection"
        points.append({"date": d, "offset_days": offset, "retention": r, "segment": segment})
    return points


def _clamp_stability(value: float, params: RetentionParams) -> float:
    """Keep stability within sensible positive bounds."""
    return round(max(params.min_stability_days, min(params.max_stability_days, value)), 3)
