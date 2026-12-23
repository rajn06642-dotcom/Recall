"""Tests for review fixes: blind quiz verification, retention updates, locks, streak, planner, syllabus, Google auth."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.kp_compat import _compute_streak_days
from app.config import Settings
from app.genai.gemini_client import GeminiClientError
from app.genai.quiz import (
    MixedQuestion,
    MixedQuizPayload,
    MixedVerifyItem,
    MixedVerifyPayload,
    generate_mixed_kp_quiz,
)
from app.main import create_app


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=None,
        google_cloud_location="us-central1",
        gemini_api_key=None,
        gemini_timeout_seconds=10,
        gemini_max_retries=0,
        db_path=tmp_path / "review_test.db",
        ml_model_path=tmp_path / "missing_model.joblib",
        ml_metrics_path=tmp_path / "missing_metrics.json",
        allowed_origins=("http://localhost:5173",),
        seed_demo_data=False,
        target_recall_threshold=0.70,
        default_initial_stability=8.0,
        min_stability_days=1.0,
        max_stability_days=180.0,
    )


def _register_and_headers(client: TestClient, email: str = "learner@example.com") -> tuple[str, dict[str, str]]:
    res = client.post(
        "/auth/register",
        json={"name": "Test Learner", "email": email, "password": "Password123!"},
    )
    assert res.status_code == 200
    data = res.json()
    return data["student"]["id"], {"Authorization": f"Bearer {data['token']}"}


def test_streak_returns_zero_when_last_activity_is_40_days_ago() -> None:
    old_iso = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
    assert _compute_streak_days([{"created_at": old_iso}]) == 0
    today_iso = datetime.now(timezone.utc).isoformat()
    assert _compute_streak_days([{"created_at": today_iso}]) == 1


def test_mixed_quiz_runs_blind_verifier_and_drops_disagreements() -> None:
    class FakeClient:
        is_configured = True

        def __init__(self, fail_verify: bool = False) -> None:
            self.fail_verify = fail_verify
            self.calls = 0

        def generate_structured(self, prompt: str, schema, temperature: float = 0.0):
            self.calls += 1
            if schema is MixedQuizPayload:
                return MixedQuizPayload(
                    questions=[
                        MixedQuestion(
                            question_type="mcq",
                            prompt="What is len([1, 2, 3]) in Python?",
                            options=["1", "2", "3", "4"],
                            correct_indices=[2],
                            explanation="List has 3 items.",
                            real_world_takeaway="Used in bounds checks.",
                        ),
                        MixedQuestion(
                            question_type="mcq",
                            prompt="What is 2 + 2?",
                            options=["3", "4", "5", "6"],
                            correct_indices=[0],  # Intentionally wrong author key!
                            explanation="Bad key.",
                            real_world_takeaway="Arithmetic.",
                        ),
                    ]
                )
            if self.fail_verify:
                raise GeminiClientError("verifier down")
            # Parse the shuffled option indices from the blind-verifier prompt just like a real LLM
            import re
            answers = []
            for q_num, target_opt in ((1, "3"), (2, "4")):
                m = re.search(rf"Q{q_num} .*?(?=\nQ\d|\Z)", prompt, re.S)
                block = m.group(0) if m else ""
                idx_match = re.search(rf"(\d)\.\s*{re.escape(target_opt)}\b", block)
                chosen = int(idx_match.group(1)) if idx_match else 0
                answers.append(MixedVerifyItem(question_number=q_num, correct_indices=[chosen]))
            return MixedVerifyPayload(answers=answers)

    qs, stats = generate_mixed_kp_quiz(
        subject="Python",
        topic_name="Python Fundamentals",
        level="beginner",
        difficulty=2,
        num_questions=2,
        client=FakeClient(fail_verify=False),
    )
    assert len(qs) == 1
    assert qs[0]["prompt"] == "What is len([1, 2, 3]) in Python?"
    assert stats.verifier_checked == 2
    assert stats.verifier_agreed == 1
    assert stats.verifier_dropped == 1
    assert stats.verifier_skipped_or_failed is False

    _, fail_stats = generate_mixed_kp_quiz(
        subject="Python",
        topic_name="Python Fundamentals",
        level="beginner",
        difficulty=2,
        num_questions=2,
        client=FakeClient(fail_verify=True),
    )
    assert fail_stats.verifier_skipped_or_failed is True


def test_study_session_and_plan_completion_update_retention(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    client = TestClient(app)
    student_id, headers = _register_and_headers(client)

    pred_before = client.get(f"/predictions/{student_id}/python-fundamentals?level=beginner", headers=headers).json()
    assert pred_before["forecast"] == [] and pred_before["review_count"] == 0
    assert pred_before["retention_estimate"] == pred_before["curve"][0]["model"] == 50

    sess_res = client.post(
        "/learning-sessions",
        json={"topic_id": "python-fundamentals", "level": "beginner", "duration_minutes": 45, "notes": "Reviewed loops"},
        headers=headers,
    )
    assert sess_res.status_code == 200

    pred_after = client.get(f"/predictions/{student_id}/python-fundamentals?level=beginner", headers=headers).json()
    assert [pt["days_ahead"] for pt in pred_after["forecast"]] == [0, 1, 3, 7]
    assert pred_after["forecast"][0]["recall"] == pred_after["retention_estimate"]
    assert pred_after["retention_estimate"] > pred_before["retention_estimate"]
    assert pred_after["stability_days"] >= pred_before["stability_days"]

    plan_res = client.post(
        f"/plan/{student_id}/regenerate",
        json={"daily_minutes": 60, "exam_date": (date.today() + timedelta(days=14)).isoformat()},
        headers=headers,
    )
    assert plan_res.status_code == 200
    assert plan_res.json()["daily_minutes"] == 60
    items = plan_res.json()["items"]
    assert len(items) > 0

    done_res = client.post(f"/plan/{items[0]['id']}/complete", headers=headers)
    assert done_res.status_code == 200
    done_topic = items[0]["topic_id"]
    done_level = items[0]["level"]
    pred_done = client.get(f"/predictions/{student_id}/{done_topic}?level={done_level}", headers=headers).json()
    assert pred_done["retention_estimate"] == pred_done["curve"][0]["model"] == 92


def test_level_lock_blocks_locked_quiz_unless_placement(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    client = TestClient(app)
    _, headers = _register_and_headers(client)

    locked = client.get("/quiz/python-fundamentals?level=hard&source=bank", headers=headers)
    assert locked.status_code == 403

    placement = client.get("/quiz/python-fundamentals?level=hard&source=bank&placement=1", headers=headers)
    assert placement.status_code == 200


def test_syllabus_analyzer_and_google_login(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    client = TestClient(app)

    with patch(
        "app.api.kp_compat._verify_google_id_token",
        return_value={"email": "google.user@example.com", "name": "Google User", "email_verified": True},
    ):
        g_res = client.post("/auth/google", json={"credential": "fake-google-id-token-123456"})
    assert g_res.status_code == 200
    g_data = g_res.json()
    assert g_data["student"]["email"] == "google.user@example.com"
    headers = {"Authorization": f"Bearer {g_data['token']}"}

    syl_res = client.post(
        "/ai/analyze-syllabus",
        json={"text": "Python dictionaries, list comprehensions, exception handling"},
        headers=headers,
    )
    assert syl_res.status_code == 200
    assert len(syl_res.json()["subtopics"]) >= 1


def test_tutor_context_short_answers_and_provider_outage(tmp_path: Path) -> None:
    import json
    from app.api.kp_compat import TutorChatPayload

    client = TestClient(create_app(_make_settings(tmp_path)))
    _, headers = _register_and_headers(client)
    history = [{"role": "user", "content": "What is 19 times 17?"}, {"role": "assistant", "content": "323"}]
    body = {"message": "Divide that by 17.", "history": history}
    with patch("app.api.kp_compat.GeminiClient.generate_structured", return_value=TutorChatPayload(reply="19")) as call:
        response = client.post("/ai/chat", headers=headers, json=body)
        assert response.json()["reply"] == "19"
        context = json.loads(call.call_args.kwargs["prompt"])
        assert context["latest_message"] == body["message"]
        assert context["history"] == history
        assert context["missed_questions"] == []
    assert client.post("/ai/chat", headers=headers, json={"message": "  "}).status_code == 400
    assert client.post("/ai/chat", headers=headers, json=body).status_code == 503
    quiz = client.post("/llm/generate-quiz", headers=headers, json={"topic_id": "python-fundamentals"})
    question = quiz.json()["questions"][0]
    assert question["question"] and question["correct_answer"] in question["options"]


def test_tutor_checks_attempt_ownership_and_respects_topic_change(tmp_path: Path) -> None:
    import json
    from app.api.kp_compat import TutorChatPayload

    client = TestClient(create_app(_make_settings(tmp_path)))
    uid, headers = _register_and_headers(client)
    body = {"message": "Explain my mistakes", "attempt_id": "example"}
    attempt = {"review": [{"correct": False, "prompt": "Add 2 and 3", "your_answer": "6",
                            "correct_answer": "5", "explanation": "2 + 3 = 5"}]}
    with patch("app.api.kp_compat.get_kp_attempt", return_value=("someone-else", attempt)):
        assert client.post("/ai/chat", headers=headers, json=body).status_code == 403
    with patch("app.api.kp_compat.get_kp_attempt", return_value=(uid, attempt)):
        assert "2 + 3 = 5" in client.post("/ai/chat", headers=headers, json=body).json()["reply"]
        body["message"] = "What is water?"
        with patch("app.api.kp_compat.GeminiClient.generate_structured", return_value=TutorChatPayload(reply="H2O")) as call:
            assert client.post("/ai/chat", headers=headers, json=body).json()["reply"] == "H2O"
            assert json.loads(call.call_args.kwargs["prompt"])["missed_questions"] == []


def test_syllabus_preserves_end_and_rejects_invented_topics(tmp_path: Path) -> None:
    from app.api.kp_compat import SyllabusAnalysisPayload

    client = TestClient(create_app(_make_settings(tmp_path)))
    _, headers = _register_and_headers(client)
    text = "\n".join(f"Unit {i} - Training topic {i}" for i in range(100)) + "\nFinal section on graphs"
    fake = SyllabusAnalysisPayload(subtopics=[{"name": "Invented topic", "difficulty": 3, "prerequisites": []}])
    with patch("app.api.kp_compat.GeminiClient.generate_structured", return_value=fake) as call:
        response = client.post("/ai/analyze-syllabus", headers=headers, json={"text": text})
        assert "Final section on graphs" in call.call_args.kwargs["prompt"]
        result = response.json()
        assert result["source"] == "fallback"
        assert len(result["subtopics"]) == 101
        assert result["subtopics"][-1] == {"name": "Final section on graphs", "difficulty": None, "prerequisites": []}
    assert client.post("/ai/analyze-syllabus", headers=headers, json={"text": "a" * 60001}).status_code == 413
