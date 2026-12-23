"""Tests for LearnerProfileService, TopicMemoryStateService, shrinkage, deduplication, and isolation."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.learner_profile import (
    LearnerProfileService,
    PRIOR_ACCURACY_PCT,
    TopicMemoryStateService,
    build_personalized_explanations,
)


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=None,
        google_cloud_location="us-central1",
        gemini_api_key=None,
        gemini_timeout_seconds=10,
        gemini_max_retries=0,
        db_path=tmp_path / "profile_test.db",
        ml_model_path=tmp_path / "missing_model.joblib",
        ml_metrics_path=tmp_path / "missing_metrics.json",
        allowed_origins=("http://localhost:5173",),
        seed_demo_data=False,
        target_recall_threshold=0.70,
        default_initial_stability=8.0,
        min_stability_days=1.0,
        max_stability_days=180.0,
    )


def _register(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    res = client.post(
        "/auth/register",
        json={"name": "Learner", "email": email, "password": "Password123!"},
    )
    assert res.status_code == 200
    d = res.json()
    return d["student"]["id"], {"Authorization": f"Bearer {d['token']}"}


def test_cold_start_shrinkage_and_user_isolation(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    client = TestClient(app)
    s1, h1 = _register(client, "user1@example.com")
    s2, h2 = _register(client, "user2@example.com")

    # Cold start uses conservative population prior
    p1_cold = client.get(f"/profile/{s1}", headers=h1).json()
    assert p1_cold["personalization_strength"] == 0.0
    assert p1_cold["average_retrieval_accuracy"] == PRIOR_ACCURACY_PCT

    # User 1 completes a 100% quiz -> shrinkage prevents jumping straight to 100%
    quiz = client.get("/quiz/python-fundamentals?level=beginner&source=bank", headers=h1).json()
    raw_qs = app.state.catalog.get_raw_questions("python-fundamentals", "beginner")
    answers = {}
    for q in quiz["questions"]:
        raw = next(r for r in raw_qs if r["id"] == q["id"])
        answers[q["id"]] = raw.get("correct_answers") or raw.get("correct_answer")
    sub = client.post(
        "/quiz/submit",
        json={"topic_id": "python-fundamentals", "level": "beginner", "quiz_id": quiz["quiz_id"], "answers": answers},
        headers=h1,
    )
    assert sub.status_code == 200

    p1_warm = client.get(f"/profile/{s1}", headers=h1).json()
    assert p1_warm["total_assessments"] == 1
    assert 0.0 < p1_warm["personalization_strength"] < 0.3
    assert PRIOR_ACCURACY_PCT < p1_warm["average_retrieval_accuracy"] < 100.0

    # User 2's profile remains completely isolated and unaffected by User 1
    p2 = client.get(f"/profile/{s2}", headers=h2).json()
    assert p2["total_assessments"] == 0
    assert p2["average_retrieval_accuracy"] == PRIOR_ACCURACY_PCT

    # Cross-user access is strictly forbidden
    assert client.get(f"/profile/{s1}", headers=h2).status_code == 403
    assert client.get(f"/profile/{s1}/topics/python-fundamentals", headers=h2).status_code == 403


def test_duplicate_event_protection_and_explanations(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    app = create_app(settings)
    client = TestClient(app)
    s1, _ = _register(client, "dedup@example.com")

    d0 = date(2026, 12, 1)
    st1, applied1 = TopicMemoryStateService.record_event(
        settings.db_path, s1, "python-fundamentals", "beginner", 2, d0, quiz_score_pct=40.0, event_key="ev-1"
    )
    assert applied1 is True
    assert st1["review_count"] == 1

    # Re-sending exact same event_key must be ignored idempotently
    st_dup, applied_dup = TopicMemoryStateService.record_event(
        settings.db_path, s1, "python-fundamentals", "beginner", 2, d0, quiz_score_pct=40.0, event_key="ev-1"
    )
    assert applied_dup is False
    assert st_dup["review_count"] == 1

    # Second failure on same day triggers repeated mistakes + same-day explanation
    st2, applied2 = TopicMemoryStateService.record_event(
        settings.db_path, s1, "python-fundamentals", "beginner", 2, d0, quiz_score_pct=30.0, event_key="ev-2"
    )
    assert applied2 is True
    assert st2["failed_retrievals"] == 2
    profile = LearnerProfileService.compute_and_save(settings.db_path, s1, as_of=d0)
    reasons = build_personalized_explanations(profile, st2)
    assert any("repeated mistakes" in r.lower() for r in reasons)
    assert any("same day" in r.lower() for r in reasons)
