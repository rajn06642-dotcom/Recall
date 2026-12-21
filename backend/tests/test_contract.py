"""Contract tests verifying KnowledgePulse API responses against dumped mock JSON.

Rules:
- Recursive key comparison: every key present in the mock fixture must exist in
  the real response (extra keys allowed; nullable values allowed).
- For non-empty arrays, compare the first element recursively.
- Strict security check: GET /quiz/{topic_id} MUST NEVER expose answer fields.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.catalog import grade_question

CONTRACT_DIR = Path(__file__).resolve().parent / "contract"
FORBIDDEN_QUIZ_KEYS = {
    "correct_answer",
    "correct_answers",
    "explanation",
    "real_world_takeaway",
    "wrong_option_reasons",
}


def _load_fixture(name: str) -> Any:
    return json.loads((CONTRACT_DIR / f"{name}.json").read_text(encoding="utf-8"))


def assert_contract_keys(expected: Any, actual: Any, path: str = "$") -> None:
    """Recursively verify every key in `expected` exists in `actual`."""
    if expected is None or actual is None:
        return
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path}: expected dict, got {type(actual).__name__}"
        for key, exp_val in expected.items():
            assert key in actual, f"{path}: missing key '{key}' (actual keys: {sorted(actual.keys())})"
            assert_contract_keys(exp_val, actual[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert isinstance(actual, list), f"{path}: expected list, got {type(actual).__name__}"
        if expected and actual:
            assert_contract_keys(expected[0], actual[0], f"{path}[0]")


def _find_forbidden_keys(obj: Any, forbidden: set[str], path: str = "$") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in forbidden:
                hits.append(f"{path}.{k}")
            hits.extend(_find_forbidden_keys(v, forbidden, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            hits.extend(_find_forbidden_keys(item, forbidden, f"{path}[{i}]"))
    return hits


def _make_client(tmp_path: Path) -> tuple[TestClient, dict[str, str], str]:
    settings = Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=None,
        google_cloud_location="us-central1",
        gemini_api_key=None,
        gemini_timeout_seconds=10,
        gemini_max_retries=0,
        db_path=tmp_path / "contract.db",
        ml_model_path=Path(__file__).resolve().parent.parent / "ml" / "artifacts" / "model.joblib",
        ml_metrics_path=Path(__file__).resolve().parent.parent / "ml" / "artifacts" / "metrics.json",
        allowed_origins=("http://localhost:5173",),
        seed_demo_data=True,
        target_recall_threshold=0.70,
        default_initial_stability=8.0,
        min_stability_days=1.0,
        max_stability_days=180.0,
    )
    app = create_app(settings)
    client = TestClient(app)

    reg = client.post(
        "/auth/register",
        json={"name": "Contract Tester", "email": "contract@test.dev", "password": "Password123!"},
    )
    assert reg.status_code == 200
    assert_contract_keys(_load_fixture("auth_register"), reg.json())
    token = reg.json()["token"]
    student_id = reg.json()["student"]["id"]
    return client, {"Authorization": f"Bearer {token}"}, student_id


def test_phase1_contract_and_quiz_security(tmp_path: Path) -> None:
    client, headers, student_id = _make_client(tmp_path)

    # Auth login
    login = client.post("/auth/login", json={"email": "contract@test.dev", "password": "Password123!"})
    assert login.status_code == 200
    assert_contract_keys(_load_fixture("auth_login"), login.json())

    # 403 when accessing another student's data
    forbidden = client.get("/dashboard/demo-student-01", headers=headers)
    assert forbidden.status_code == 403

    # 401 without token
    assert client.get(f"/dashboard/{student_id}").status_code == 401

    # Catalog
    assert_contract_keys(_load_fixture("subjects"), client.get("/subjects").json())
    assert_contract_keys(_load_fixture("topics"), client.get("/topics", headers=headers).json())
    assert_contract_keys(
        _load_fixture("topic_detail"),
        client.get("/topics/python-fundamentals", headers=headers).json(),
    )

    # Quiz GET — contract + STRICT NO-ANSWER LEAK CHECK
    quiz_get = client.get("/quiz/python-fundamentals?level=beginner&count=6&source=bank", headers=headers)
    assert quiz_get.status_code == 200
    quiz_body = quiz_get.json()
    assert_contract_keys(_load_fixture("quiz_get"), quiz_body)
    assert _find_forbidden_keys(quiz_body, FORBIDDEN_QUIZ_KEYS) == []

    # Quiz AI fallback (offline mode returns source="fallback" and verified=False)
    quiz_ai = client.get("/quiz/python-fundamentals?level=beginner&count=3&source=ai", headers=headers)
    assert quiz_ai.status_code == 200
    assert quiz_ai.json()["source"] in ("gemini", "fallback")
    assert _find_forbidden_keys(quiz_ai.json(), FORBIDDEN_QUIZ_KEYS) == []

    # Quiz submit + attempt fetch
    submit = client.post(
        "/quiz/submit",
        headers=headers,
        json={"topic_id": "python-fundamentals", "level": "beginner", "answers": {}, "hints_used": []},
    )
    assert submit.status_code == 200
    assert_contract_keys(_load_fixture("quiz_submit"), submit.json())
    attempt_id = submit.json()["attempt_id"]

    attempt = client.get(f"/attempts/{attempt_id}", headers=headers)
    assert attempt.status_code == 200
    assert_contract_keys(_load_fixture("attempt"), attempt.json())

    # Dashboard, prediction, plan
    dash = client.get(f"/dashboard/{student_id}", headers=headers)
    assert dash.status_code == 200
    assert_contract_keys(_load_fixture("dashboard"), dash.json())

    pred = client.get(f"/predictions/{student_id}/python-fundamentals?level=beginner", headers=headers)
    assert pred.status_code == 200
    assert_contract_keys(_load_fixture("prediction"), pred.json())
    assert len(pred.json()["curve"]) == 31  # days 0..30

    plan = client.get(f"/plan/{student_id}", headers=headers)
    assert plan.status_code == 200
    assert_contract_keys(_load_fixture("plan"), plan.json())
    first_item_id = plan.json()["items"][0]["id"]
    assert client.post(f"/plan/{first_item_id}/complete", headers=headers).status_code == 200
    assert client.post(f"/plan/{student_id}/regenerate", headers=headers).status_code == 200

    # Evaluation
    assert_contract_keys(_load_fixture("evaluation_model"), client.get("/evaluation/model").json())
    assert_contract_keys(_load_fixture("evaluation_system"), client.get("/evaluation/system").json())


def test_server_side_grading_all_types() -> None:
    # multi_select (all-or-nothing)
    ms_q = {
        "id": "ms1",
        "type": "multi_select",
        "prompt": "Pick two",
        "correct_answers": ["A", "C"],
        "explanation": "A and C.",
    }
    assert grade_question(ms_q, ["C", "A"])["correct"] is True
    assert grade_question(ms_q, ["A"])["correct"] is False
    assert grade_question(ms_q, ["A", "B", "C"])["correct"] is False

    # case_study (sub_questions)
    cs_q = {
        "id": "cs1",
        "type": "case_study",
        "prompt": "Case",
        "sub_questions": [
            {"id": "s1", "prompt": "Q1", "correct_answer": "X", "explanation": "Ex1"},
            {"id": "s2", "prompt": "Q2", "correct_answer": "Y", "explanation": "Ex2"},
        ],
        "explanation": "Case explanation",
    }
    assert grade_question(cs_q, {"s1": "X", "s2": "Y"})["correct"] is True
    assert grade_question(cs_q, {"s1": "X", "s2": "Z"})["correct"] is False

    # code_output / bug_fix / scenario / mcq
    for q_type in ("mcq", "scenario", "code_output", "bug_fix"):
        q = {"id": q_type, "type": q_type, "prompt": "P", "correct_answer": "Ans", "explanation": "Exp"}
        assert grade_question(q, "Ans")["correct"] is True
        assert grade_question(q, "Wrong")["correct"] is False
