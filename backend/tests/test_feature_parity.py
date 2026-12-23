"""Tests verifying training-serving feature parity, anti-leakage, missingness, and privacy export."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repository import save_kp_attempt, upsert_unit
from app.services.features import (
    BASELINE_FEATURES,
    CANDIDATE_FEATURES,
    extract_baseline_features,
    extract_features_before_event,
    to_ordered_vector,
)
from app.services.ml_service import FEATURE_COLUMNS, build_candidate_feature_row, build_feature_row
from app.services.training_export import anonymize_student_id, export_consented_student_rows


def test_training_serving_baseline_and_candidate_feature_parity() -> None:
    d0 = date(2026, 11, 1)
    events = [
        (d0, 72.0, 3),
        (d0 + timedelta(days=4), 84.0, 4),
        (d0 + timedelta(days=10), 90.0, None),
    ]
    assert FEATURE_COLUMNS == BASELINE_FEATURES

    srv_base = build_feature_row(difficulty=3, events=events, days_since_last_review=5.0)
    trn_base = extract_baseline_features(difficulty=3, prior_events=events, days_since_last_review=5.0)
    assert list(srv_base.keys()) == BASELINE_FEATURES
    assert srv_base == trn_base
    assert all(isinstance(v, float) for v in srv_base.values())

    srv_cand = build_candidate_feature_row(
        difficulty=3, events=events, days_since_last_review=5.0, as_of=d0 + timedelta(days=15)
    )
    trn_cand = extract_features_before_event(
        difficulty=3, prior_events=events, days_since_last_review=5.0, as_of=d0 + timedelta(days=15)
    )
    assert srv_cand == trn_cand
    vec = to_ordered_vector(srv_cand, CANDIDATE_FEATURES)
    assert len(vec) == len(CANDIDATE_FEATURES)


def test_no_target_leakage_and_missing_vs_zero_indicators() -> None:
    d0 = date(2026, 12, 1)
    prior = [(d0, 80.0, None)]

    # Adding a future quiz (target=0% on d0+5) must NOT leak into features extracted before d0+5
    f_before = extract_features_before_event(3, prior, days_since_last_review=5.0, as_of=d0 + timedelta(days=5))
    assert f_before["last_quiz_score"] == 0.80
    assert f_before["has_hint_data"] == 0.0
    assert f_before["has_response_time"] == 0.0
    assert f_before["has_self_rating"] == 0.0
    assert f_before["has_quiz_history"] == 1.0

    # Missing quiz score vs 0.0% quiz score must be distinguishable
    f_missing = extract_features_before_event(3, [(d0, None, 3)], days_since_last_review=2.0, as_of=d0 + timedelta(days=2))
    f_zero = extract_features_before_event(3, [(d0, 0.0, 3)], days_since_last_review=2.0, as_of=d0 + timedelta(days=2))
    assert f_missing["has_quiz_history"] == 0.0
    assert f_zero["has_quiz_history"] == 1.0
    assert f_zero["last_quiz_score"] == 0.0


def test_privacy_conscious_consented_export_strips_pii(tmp_path: Path) -> None:
    settings = Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=None,
        google_cloud_location="us-central1",
        gemini_api_key=None,
        gemini_timeout_seconds=10,
        gemini_max_retries=0,
        db_path=tmp_path / "export_test.db",
        ml_model_path=tmp_path / "missing_model.joblib",
        ml_metrics_path=tmp_path / "missing_metrics.json",
        allowed_origins=("http://localhost:5173",),
        seed_demo_data=False,
        target_recall_threshold=0.70,
        default_initial_stability=8.0,
        min_stability_days=1.0,
        max_stability_days=180.0,
    )
    app = create_app(settings)
    client = TestClient(app)
    reg = client.post(
        "/auth/register",
        json={"name": "Private User", "email": "private@example.com", "password": "Password123!"},
    ).json()
    sid = reg["student"]["id"]

    d0 = date(2026, 12, 1)
    upsert_unit(
        settings.db_path,
        sid,
        "python-fundamentals",
        "beginner",
        best_score=85.0,
        last_attempt=(d0 + timedelta(days=4)).isoformat(),
        stability_days=12.0,
        review_count=2,
        unlocked=True,
        events=[[d0.isoformat(), 70.0, 3], [(d0 + timedelta(days=4)).isoformat(), 85.0, 4]],
    )
    save_kp_attempt(
        settings.db_path,
        "att-priv-1",
        sid,
        "python-fundamentals",
        "beginner",
        70.0,
        4,
        6,
        f"{d0.isoformat()}T10:00:00Z",
        {"total_questions": 6, "hints_used_count": 1},
    )

    assert export_consented_student_rows(settings.db_path, sid, consent_granted=False) == []
    rows = export_consented_student_rows(settings.db_path, sid, consent_granted=True)
    assert len(rows) == 1
    row = rows[0]
    assert row["data_source"] == "real_consented"
    assert row["learner_pseudonym"] == anonymize_student_id(sid)
    assert "private@example.com" not in str(row)
    assert "Private User" not in str(row)
    assert row["last_quiz_score"] == 0.70  # Strictly prior score, NOT target 85.0!
    assert row["recalled_correctly"] == 1
