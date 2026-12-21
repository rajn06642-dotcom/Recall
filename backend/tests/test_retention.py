"""Unit tests for the pure-Python retention math engine."""

from __future__ import annotations

import math
from datetime import date, timedelta

import pytest

from app.services.retention import (
    DEFAULT_PARAMS,
    classify_risk,
    compute_forgetting_window,
    compute_retention,
    days_until_threshold,
    format_forgetting_window,
    initial_stability_for_difficulty,
    recompute_topic_stability,
    update_stability,
)


class TestComputeRetention:
    def test_day_zero_is_one(self) -> None:
        assert compute_retention(0, 5.0) == pytest.approx(1.0)

    def test_matches_hand_computed_values(self) -> None:
        # t = S -> R = exp(-1) ~= 0.367879
        assert compute_retention(5.0, 5.0) == pytest.approx(math.exp(-1.0), rel=1e-6)
        # t = 2, S = 10 -> R = exp(-0.2) ~= 0.818731
        assert compute_retention(2.0, 10.0) == pytest.approx(math.exp(-0.2), rel=1e-6)
        # t = 7, S = 10 -> R = exp(-0.7) ~= 0.496585
        assert compute_retention(7.0, 10.0) == pytest.approx(math.exp(-0.7), rel=1e-6)

    def test_negative_elapsed_clamped_to_zero(self) -> None:
        assert compute_retention(-3.0, 5.0) == pytest.approx(1.0)

    def test_non_positive_stability_raises(self) -> None:
        with pytest.raises(ValueError):
            compute_retention(2.0, 0.0)
        with pytest.raises(ValueError):
            compute_retention(2.0, -4.0)


class TestRiskTierBoundaries:
    @pytest.mark.parametrize(
        ("retention", "expected"),
        [
            (0.00, "Critical"),
            (0.499, "Critical"),
            (0.50, "At Risk"),
            (0.699, "At Risk"),
            (0.70, "Stable"),
            (0.85, "Stable"),
            (0.851, "Mastered"),
            (1.00, "Mastered"),
        ],
    )
    def test_boundaries(self, retention: float, expected: str) -> None:
        assert classify_risk(retention) == expected


class TestForgettingWindow:
    def test_days_until_threshold_exact(self) -> None:
        # S = 10, threshold = 0.70 -> -10 * ln(0.70) ~= 3.5667 days
        expected = -10.0 * math.log(0.70)
        assert days_until_threshold(10.0, 0.70) == pytest.approx(expected, rel=1e-6)

    def test_forgetting_window_date(self) -> None:
        last_rev = date(2026, 12, 1)
        # -10 * ln(0.70) = 3.5667 -> rounds to 4 days
        window = compute_forgetting_window(last_rev, stability_days=10.0, threshold=0.70)
        assert window == last_rev + timedelta(days=4)

    def test_invalid_threshold_raises(self) -> None:
        with pytest.raises(ValueError):
            days_until_threshold(5.0, 0.0)
        with pytest.raises(ValueError):
            days_until_threshold(5.0, 1.0)

    def test_format_forgetting_window_overdue_and_future(self) -> None:
        today = date(2026, 12, 20)
        assert format_forgetting_window(date(2026, 12, 15), today=today) == "Overdue by 5 days"
        assert format_forgetting_window(date(2026, 12, 19), today=today) == "Overdue by 1 day"
        assert format_forgetting_window(date(2026, 12, 20), today=today) == "2026-12-20"
        assert format_forgetting_window(date(2026, 12, 25), today=today) == "2026-12-25"


class TestStabilityUpdates:
    def test_harder_topic_starts_with_lower_stability(self) -> None:
        s_easy = initial_stability_for_difficulty(1)
        s_mid = initial_stability_for_difficulty(3)
        s_hard = initial_stability_for_difficulty(5)
        assert s_easy > s_mid > s_hard
        assert s_mid == pytest.approx(DEFAULT_PARAMS.default_initial_stability)
        assert s_mid >= 8.0

    def test_good_quiz_increases_stability(self) -> None:
        s_new = update_stability(8.0, difficulty=3, quiz_score_pct=90.0)
        assert s_new > 8.0

    def test_poor_quiz_decreases_stability(self) -> None:
        s_new = update_stability(8.0, difficulty=3, quiz_score_pct=15.0)
        assert s_new < 8.0

    def test_revision_count_bonus_raises_stability(self) -> None:
        s_first = update_stability(10.0, difficulty=3, quiz_score_pct=75.0, review_count=1)
        s_later = update_stability(10.0, difficulty=3, quiz_score_pct=75.0, review_count=4)
        assert s_later > s_first

    def test_harder_topic_grows_slower_than_easy(self) -> None:
        s_easy = update_stability(8.0, difficulty=1, quiz_score_pct=85.0)
        s_hard = update_stability(8.0, difficulty=5, quiz_score_pct=85.0)
        assert s_easy > s_hard

    def test_stability_clamped_within_bounds(self) -> None:
        s_low = update_stability(1.1, difficulty=5, quiz_score_pct=0.0)
        assert s_low >= DEFAULT_PARAMS.min_stability_days
        s_high = update_stability(170.0, difficulty=1, quiz_score_pct=100.0)
        assert s_high <= DEFAULT_PARAMS.max_stability_days

    def test_recompute_chronological_replay(self) -> None:
        events = [
            (date(2026, 12, 1), None, 3),
            (date(2026, 12, 5), 85.0, None),
            (date(2026, 12, 12), 92.0, None),
        ]
        stability, last_date = recompute_topic_stability(difficulty=3, events=events)
        assert last_date == date(2026, 12, 12)
        assert stability > initial_stability_for_difficulty(3)
        # Verify realistic recall after 10 days (> 60% for strong repeated learner)
        assert compute_retention(10.0, stability) > 0.60
