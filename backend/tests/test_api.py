"""Offline FastAPI TestClient integration tests covering all API endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _make_test_settings(tmp_path: Path, seed_demo: bool = False) -> Settings:
    return Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=None,
        google_cloud_location="us-central1",
        gemini_api_key=None,
        gemini_timeout_seconds=10,
        gemini_max_retries=0,
        db_path=tmp_path / "api_test.db",
        ml_model_path=tmp_path / "missing_model.joblib",
        ml_metrics_path=tmp_path / "missing_metrics.json",
        allowed_origins=("http://localhost:5173",),
        seed_demo_data=seed_demo,
        target_recall_threshold=0.70,
        default_initial_stability=8.0,
        min_stability_days=1.0,
        max_stability_days=180.0,
    )


def test_health_reports_missing_ml_model(tmp_path: Path) -> None:
    app = create_app(_make_test_settings(tmp_path))
    client = TestClient(app)

    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["ml_model_loaded"] is False
    assert "missing" in data["ml_status_message"].lower()


def test_startup_seeding_when_enabled(tmp_path: Path) -> None:
    app = create_app(_make_test_settings(tmp_path, seed_demo=True))
    client = TestClient(app)
    topics = client.get("/api/topics").json()
    assert len(topics) == 15
    assert isinstance(topics[0]["id"], str)


def test_topics_study_risk_curve_plan_quiz_progress_flow(tmp_path: Path) -> None:
    app = create_app(_make_test_settings(tmp_path))
    client = TestClient(app)

    create_res = client.post(
        "/api/topics",
        json={"subject": "ML", "title": "Gradient Descent", "difficulty": 4},
    )
    assert create_res.status_code == 201
    topic_id = create_res.json()["id"]
    assert isinstance(topic_id, str)

    dup_res = client.post(
        "/api/topics",
        json={"subject": "ML", "title": "Gradient Descent", "difficulty": 4},
    )
    assert dup_res.status_code == 409

    assert len(client.get("/api/topics").json()) == 1

    study_res = client.post(
        f"/api/topics/{topic_id}/study",
        json={"activity_type": "revision", "self_rating": 3},
    )
    assert study_res.status_code == 200
    assert study_res.json()["stability_days"] > 0

    risk_res = client.get("/api/risk")
    assert risk_res.status_code == 200
    risk_items = risk_res.json()
    assert len(risk_items) == 1
    assert risk_items[0]["topic_id"] == topic_id
    assert risk_items[0]["source"] == "formula"
    assert isinstance(risk_items[0]["forgetting_window_date"], str)

    curve_res = client.get(f"/api/topics/{topic_id}/curve")
    assert curve_res.status_code == 200
    assert len(curve_res.json()["curve"]) > 10

    assert client.get("/api/topics/unknown-str-id/curve").status_code == 404

    plan_res = client.post("/api/plan/generate", json={"daily_minutes": 45})
    assert plan_res.status_code == 200
    assert plan_res.json()["source"] == "fallback"
    assert plan_res.json()["plan"]["total_minutes"] <= 45

    latest_res = client.get("/api/plan/latest")
    assert latest_res.status_code == 200
    assert latest_res.json()["daily_budget_minutes"] == 45

    quiz_res = client.post("/api/quiz/generate", json={"topic_id": topic_id, "n": 3})
    assert quiz_res.status_code == 200
    quiz_data = quiz_res.json()
    assert quiz_data["stats"]["source"] == "fallback"
    assert quiz_data["stats"]["verified"] is False
    assert len(quiz_data["questions"]) == 3

    submit_res = client.post(
        "/api/quiz/submit",
        json={"topic_id": topic_id, "score_pct": 90.0, "total_questions": 3},
    )
    assert submit_res.status_code == 200
    assert submit_res.json()["stability_days"] > study_res.json()["stability_days"]

    q0 = quiz_data["questions"][0]
    flag_res = client.post(
        "/api/quiz/flag",
        json={
            "topic_id": topic_id,
            "stem": q0["stem"],
            "options": q0["options"],
            "correct_index": q0["correct_index"],
            "explanation": q0["explanation"],
            "reason": "Test flag",
        },
    )
    assert flag_res.status_code == 200

    prog_res = client.get("/api/progress")
    assert prog_res.status_code == 200
    assert len(prog_res.json()["flagged_questions"]) == 1
    assert len(prog_res.json()["quiz_series"]) >= 1

    metrics_res = client.get("/api/ml/metrics")
    assert metrics_res.status_code == 200
    assert metrics_res.json()["model_loaded"] is False


def test_cors_header_allows_vite_origin(tmp_path: Path) -> None:
    app = create_app(_make_test_settings(tmp_path))
    client = TestClient(app)
    res = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
