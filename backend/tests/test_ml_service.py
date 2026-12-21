"""Offline unit tests for RetentionMLService feature extraction and fallbacks."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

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
    assert abs(final_blend - round(0.5 * 0.70 + 0.5 * ml_val, 4)) < 1e-3
