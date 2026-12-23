"""Offline unit tests for RetentionMLService feature extraction and fallbacks."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
import joblib
from sklearn.linear_model import LogisticRegression
import pandas as pd

from app.services.ml_service import (
    FEATURE_COLUMNS,
    MIN_EVENTS_FOR_BLEND,
    RetentionMLService,
    build_feature_row,
)


def test_missing_model_falls_back_to_formula(tmp_path: Path) -> None:
    svc = RetentionMLService(model_path=tmp_path / "does_not_exist.joblib")
    assert svc.model_loaded is False
    assert "missing" in svc.status_message.lower()

    ml_r, final_r, source = svc.blend_recall(
        formula_recall=0.62,
        difficulty=3,
        events=[(date.today() - timedelta(days=i), 80.0, 3) for i in range(4)],
        days_since_last_review=5.0,
    )
    assert ml_r is None
    assert final_r == 0.62
    assert source == "formula"


def test_build_feature_row_cramming_and_trend() -> None:
    today = date(2026, 12, 20)
    events = [
        (today - timedelta(days=10), 60.0, 2),
        (today - timedelta(days=9), 80.0, 4),  # 1-day gap -> cramming_flag=1
    ]
    row = build_feature_row(difficulty=4, events=events, days_since_last_review=9.0)
    assert row["review_count"] == 2.0
    assert row["cramming_flag"] == 1.0
    assert abs(row["quiz_score_trend"] - 0.20) < 1e-6
    assert row["difficulty"] == 4.0


def test_blend_requires_min_events_otherwise_formula(tmp_path: Path) -> None:
    # Train tiny dummy classifier and persist via joblib
    df = pd.DataFrame(
        [[float(i % 5), float(i + 1), 3.0, 0.8 if i % 2 else 0.3, 0.0, 3.0, 0.0, 0.0] for i in range(20)],
        columns=FEATURE_COLUMNS,
    )
    y = [1 if i % 2 else 0 for i in range(20)]
    clf = LogisticRegression().fit(df, y)
    model_path = tmp_path / "model.joblib"
    joblib.dump({"model": clf, "version": "test-v1"}, model_path)

    svc = RetentionMLService(model_path=model_path)
    assert svc.model_loaded is True
    assert svc.model_version == "test-v1"

    few_events = [(date.today() - timedelta(days=5), 75.0, 3)]
    _, final_few, src_few = svc.blend_recall(0.70, 3, few_events, 5.0)
    assert src_few == "formula"
    assert final_few == 0.70

    enough_events = [
        (date.today() - timedelta(days=10 - i * 3), 75.0, 3)
        for i in range(MIN_EVENTS_FOR_BLEND)
    ]
    ml_val, final_blend, src_blend = svc.blend_recall(0.70, 3, enough_events, 4.0)
    assert src_blend == "blend"
    assert ml_val is not None
    fw, mw, _, _ = svc.compute_adaptive_weights(enough_events, 4.0, ml_available=True)
    assert abs(final_blend - round(fw * 0.70 + mw * ml_val, 4)) < 1e-3


def test_predict_recall_curve_is_monotonically_non_increasing() -> None:
    from pathlib import Path
    from app.services.ml_service import RetentionMLService

    repo_root = Path(__file__).resolve().parents[2]
    svc = RetentionMLService(
        model_path=repo_root / "ml" / "artifacts" / "model.joblib",
        metrics_path=repo_root / "ml" / "artifacts" / "metrics.json",
    )
    assert svc.model_loaded is True
    d0 = date(2026, 12, 1)
    events = [(d0, 75.0, 3), (d0 + timedelta(days=3), 82.0, 3), (d0 + timedelta(days=7), 85.0, 4)]
    days_list = [float(d) for d in range(0, 31)]
    formula_list = [0.95 ** d for d in range(0, 31)]
    curve = svc.predict_recall_curve(difficulty=3, events=events, days_list=days_list, formula_recalls=formula_list)
    assert len(curve) == 31
    ml_vals = [c[0] for c in curve if c[0] is not None]
    final_vals = [c[1] for c in curve]
    assert all(b <= a for a, b in zip(ml_vals, ml_vals[1:]))
    assert all(b <= a for a, b in zip(final_vals, final_vals[1:]))


def test_corrupted_and_incompatible_model_fall_back_safely(tmp_path: Path) -> None:
    import joblib
    from app.services.ml_service import RetentionMLService

    bad_file = tmp_path / "corrupt.joblib"
    bad_file.write_bytes(b"not-a-valid-pickle")
    svc_corrupt = RetentionMLService(model_path=bad_file)
    assert svc_corrupt.model_loaded is False
    pred = svc_corrupt.predict_hybrid(difficulty=3, events=[(date(2026, 12, 1), 80.0, 3)])
    assert pred.prediction_source == "formula"
    assert pred.ml_weight == 0.0
    assert pred.formula_weight == 1.0

    incompat_file = tmp_path / "incompat.joblib"
    joblib.dump({"model": None, "version": "bad", "features": ["unknown_col_1"]}, incompat_file)
    svc_incompat = RetentionMLService(model_path=incompat_file)
    assert svc_incompat.model_loaded is False


def test_ood_missing_scores_and_nan_safety() -> None:
    from pathlib import Path
    from app.services.ml_service import RetentionMLService

    repo_root = Path(__file__).resolve().parents[2]
    svc = RetentionMLService(
        model_path=repo_root / "ml" / "artifacts" / "model.joblib",
        metrics_path=repo_root / "ml" / "artifacts" / "metrics.json",
    )
    d0 = date(2026, 11, 1)
    scored_events = [(d0, 75.0, 3), (d0 + timedelta(days=4), 82.0, 3), (d0 + timedelta(days=8), 88.0, 4)]
    unscored_events = [(d0, None, 3), (d0 + timedelta(days=4), None, 3), (d0 + timedelta(days=8), None, 4)]

    _, w_scored, q_scored, _ = svc.compute_adaptive_weights(scored_events, days_since_last_review=5.0, ml_available=True)
    _, w_unscored, q_unscored, _ = svc.compute_adaptive_weights(unscored_events, days_since_last_review=5.0, ml_available=True)
    _, w_ood, _, _ = svc.compute_adaptive_weights(scored_events, days_since_last_review=90.0, ml_available=True)

    assert w_scored > w_unscored
    assert w_scored > w_ood
    assert q_scored in ("moderate", "high")
    assert q_unscored in ("moderate", "high")

    # NaN / Inf safety
    assert svc.predict_recall(3, scored_events, float("nan")) is None
    ml_val, final_val, src = svc.blend_recall(0.75, 3, scored_events, float("inf"))
    assert ml_val is None
    assert src == "formula"
    assert final_val == 0.75

    # Unified HybridPrediction contract
    hp = svc.predict_hybrid(3, scored_events, as_of=d0 + timedelta(days=12))
    assert 0.0 <= hp.final_recall <= 1.0
    assert hp.formula_weight + hp.ml_weight == pytest.approx(1.0, abs=1e-4)
    assert hp.prediction_source == "blend"
    assert len(hp.explanation_factors) >= 1
    assert hp.next_review_date >= (d0 + timedelta(days=8)).isoformat()
