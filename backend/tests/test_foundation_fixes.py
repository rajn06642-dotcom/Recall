"""Regression tests for Phase 2 foundational fixes."""

from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import PROJECT_ROOT, Settings, load_settings
from app.main import create_app
from app.repository import store_generated_quiz


def _load_sync_fn():
    spec = importlib.util.spec_from_file_location("root_ml_sync", PROJECT_ROOT / "ml" / "sync_artifacts.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.sync_deployment_artifacts


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=None,
        google_cloud_location="us-central1",
        gemini_api_key=None,
        gemini_timeout_seconds=10,
        gemini_max_retries=0,
        db_path=tmp_path / "foundation_test.db",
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
        json={"name": "Foundation User", "email": email, "password": "Password123!"},
    )
    assert res.status_code == 200
    data = res.json()
    return data["student"]["id"], {"Authorization": f"Bearer {data['token']}"}


def test_attempt_history_includes_review_and_explain_checks_owner(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    client = TestClient(app)
    s1, h1 = _register(client, "s1@example.com")
    _, h2 = _register(client, "s2@example.com")

    quiz = client.get("/quiz/python-fundamentals?level=beginner&source=bank", headers=h1).json()
    answers = {q["id"]: q["options"][0] for q in quiz["questions"]}
    sub = client.post(
        "/quiz/submit",
        json={"topic_id": "python-fundamentals", "level": "beginner", "quiz_id": quiz["quiz_id"], "answers": answers},
        headers=h1,
    ).json()
    attempt_id = sub["attempt_id"]

    hist = client.get(f"/attempts/student/{s1}", headers=h1).json()["attempts"]
    assert len(hist) == 1
    assert hist[0]["total_questions"] == len(quiz["questions"])
    assert len(hist[0]["review"]) == len(quiz["questions"])

    # Another student cannot inspect s1's attempt in /llm/explain
    forbidden = client.post(
        "/llm/explain",
        json={"topic_id": "python-fundamentals", "level": "beginner", "attempt_id": attempt_id, "question": "Explain mistakes"},
        headers=h2,
    )
    assert forbidden.status_code == 403

    # Owner gets fallback/explanation cleanly without tuple bug
    ok_res = client.post(
        "/llm/explain",
        json={"topic_id": "python-fundamentals", "level": "beginner", "attempt_id": attempt_id, "question": "Explain mistakes"},
        headers=h1,
    )
    assert ok_res.status_code == 200
    assert "answer" in ok_res.json()


def test_generated_quiz_enforces_owner_and_expiry(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    app = create_app(settings)
    client = TestClient(app)
    s1, h1 = _register(client, "owner@example.com")
    _, h2 = _register(client, "other@example.com")

    q_sample = [{
        "id": "ai-1",
        "type": "mcq",
        "level": "beginner",
        "prompt": "What is 1+1?",
        "options": ["1", "2", "3", "4"],
        "correct_answer": "2",
        "explanation": "1+1=2",
    }]
    future_iso = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    past_iso = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()

    store_generated_quiz(settings.db_path, "aiquiz-owned", s1, "python-fundamentals", "beginner", "gemini", True, q_sample, future_iso)
    store_generated_quiz(settings.db_path, "aiquiz-expired", s1, "python-fundamentals", "beginner", "gemini", True, q_sample, past_iso)

    wrong_user = client.post(
        "/quiz/submit",
        json={"topic_id": "python-fundamentals", "level": "beginner", "quiz_id": "aiquiz-owned", "answers": {"ai-1": "2"}},
        headers=h2,
    )
    assert wrong_user.status_code == 403

    expired = client.post(
        "/quiz/submit",
        json={"topic_id": "python-fundamentals", "level": "beginner", "quiz_id": "aiquiz-expired", "answers": {"ai-1": "2"}},
        headers=h1,
    )
    assert expired.status_code == 410


def test_config_validation_and_artifact_sync(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TARGET_RECALL_THRESHOLD", "1.5")
    with pytest.raises(ValueError):
        load_settings()

    monkeypatch.setenv("TARGET_RECALL_THRESHOLD", "0.70")
    hashes = _load_sync_fn()()
    assert "model.joblib" in hashes and "metrics.json" in hashes
