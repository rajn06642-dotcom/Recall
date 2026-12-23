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


class TestAdaptiveAndPowerLawEngine:
    def test_first_learning_session_with_self_rating_vs_missing(self) -> None:
        from app.services.retention import RetentionParams, replay_adaptive_memory

        d0 = date(2026, 12, 1)
        st_rating = replay_adaptive_memory(3, [(d0, None, 4)], as_of=d0)
        st_plain = replay_adaptive_memory(3, [(d0, None, None)], as_of=d0)
        assert st_rating.review_count == 1
        assert st_rating.last_self_rating == 4
        assert st_rating.last_quiz_score_pct is None
        assert st_rating.stability_days > initial_stability_for_difficulty(3)
        assert st_plain.review_count == 1
        assert st_plain.successful_retrievals == 1

    def test_same_day_repeated_reviews_have_diminishing_returns(self) -> None:
        from app.services.retention import replay_adaptive_memory

        d0 = date(2026, 12, 1)
        crammed = [(d0, 90.0, None)] * 5
        spaced = [(d0 + timedelta(days=i * 4), 90.0, None) for i in range(5)]

        st_cram = replay_adaptive_memory(3, crammed, as_of=d0)
        st_space = replay_adaptive_memory(3, spaced, as_of=d0 + timedelta(days=16))
        assert st_cram.stability_days < st_space.stability_days
        assert st_cram.stability_days < 25.0  # Cramming must not explode to 180d

    def test_zero_quiz_score_vs_missing_and_no_reset_to_100(self) -> None:
        from app.services.retention import replay_adaptive_memory

        d0 = date(2026, 12, 1)
        st_zero = replay_adaptive_memory(3, [(d0, 0.0, None)], as_of=d0)
        st_none = replay_adaptive_memory(3, [(d0, None, 3)], as_of=d0)
        assert st_zero.last_quiz_score_pct == 0.0
        assert st_none.last_quiz_score_pct is None
        assert st_zero.retrievability < 0.25
        assert st_zero.failed_retrievals == 1
        assert st_zero.consecutive_successes == 0
        assert st_zero.stability_days < initial_stability_for_difficulty(3)

    def test_repeated_failures_and_long_gap_decay(self) -> None:
        from app.services.retention import replay_adaptive_memory

        d0 = date(2026, 10, 1)
        events = [
            (d0, 85.0, None),
            (d0 + timedelta(days=45), 30.0, None),
            (d0 + timedelta(days=47), 20.0, None),
        ]
        st = replay_adaptive_memory(4, events, as_of=d0 + timedelta(days=47))
        assert st.failed_retrievals == 2
        assert st.consecutive_successes == 0
        assert st.historical_forgetting_rate == pytest.approx(2 / 3, rel=1e-3)
        assert st.retrievability < 0.50

    def test_future_events_excluded_and_chronological_replay_deterministic(self) -> None:
        from app.services.retention import replay_adaptive_memory

        d0 = date(2026, 12, 1)
        events_ordered = [(d0, 75.0, None), (d0 + timedelta(days=5), 90.0, None), (d0 + timedelta(days=20), 100.0, None)]
        events_shuffled = [events_ordered[2], events_ordered[0], events_ordered[1]]

        st_a = replay_adaptive_memory(3, events_ordered, as_of=d0 + timedelta(days=5))
        st_b = replay_adaptive_memory(3, events_shuffled, as_of=d0 + timedelta(days=5))
        assert st_a == st_b
        assert st_a.review_count == 2  # Day-20 future event excluded

    def test_power_law_model_monotonic_and_threshold_matches(self) -> None:
        from app.services.retention import (
            RetentionParams,
            compute_power_law_retention,
            replay_adaptive_memory,
        )

        s = 12.0
        r_prev = 1.0
        for t in (0.0, 1.0, 5.0, 12.0, 30.0, 100.0, 1e6):
            r = compute_power_law_retention(t, s)
            assert 0.0 <= r <= 1.0
            assert r <= r_prev
            r_prev = r
        assert compute_power_law_retention(s, s) == pytest.approx(0.90, rel=1e-6)

        t_cross = days_until_threshold(s, 0.70, model_type="power_law")
        assert compute_power_law_retention(t_cross, s) == pytest.approx(0.70, rel=1e-6)

        d0 = date(2026, 12, 1)
        p = RetentionParams(model_type="power_law")
        st = replay_adaptive_memory(2, [(d0, 88.0, None)], as_of=d0 + timedelta(days=3), params=p)
        assert st.model_type == "power_law"
        assert st.forgetting_window_date >= d0

    def test_extreme_difficulty_and_numerical_stability(self) -> None:
        from app.services.retention import compute_power_law_retention, replay_adaptive_memory

        with pytest.raises(ValueError):
            replay_adaptive_memory(0, [])
        with pytest.raises(ValueError):
            replay_adaptive_memory(6, [])
        assert compute_retention(float("inf"), 8.0) == 0.0
        assert compute_power_law_retention(float("inf"), 8.0) == 0.0

    def test_event_based_curve_reconstruction_distinguishes_point_types(self) -> None:
        from app.services.retention import build_forgetting_curve

        d0 = date(2026, 12, 1)
        d_quiz = date(2026, 12, 5)
        events = [(d0, None, 3), (d_quiz, 85.0, None)]
        curve = build_forgetting_curve(d_quiz, 12.0, past_days=6, future_days=5, events=events, difficulty=3)
        types = {pt["point_type"] for pt in curve}
        assert "observed_quiz" in types
        assert "estimated_historical" in types
        assert "predicted_future" in types
        quiz_pt = next(pt for pt in curve if pt["date"] == d_quiz)
        assert quiz_pt["observed_quiz_score"] == pytest.approx(0.85)
