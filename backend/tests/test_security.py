"""Defensive security and reliability tests for Knowledge Plus."""

from __future__ import annotations

from pathlib import Path

from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.ml_service import RetentionMLService
from app.services.rate_limit import redact_secrets, reset_rate_limiters


def _make_security_settings(
    tmp_path: Path,
    allowed_origins: tuple[str, ...] = ("http://localhost:5173",),
) -> Settings:
    return Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=None,
        google_cloud_location="us-central1",
        gemini_api_key=None,
        gemini_timeout_seconds=10,
        gemini_max_retries=0,
        db_path=tmp_path / "sec_test.db",
        ml_model_path=tmp_path / "missing_model.joblib",
        ml_metrics_path=tmp_path / "missing_metrics.json",
        allowed_origins=allowed_origins,
        seed_demo_data=False,
        target_recall_threshold=0.70,
        default_initial_stability=8.0,
        min_stability_days=1.0,
        max_stability_days=180.0,
    )


def _register_student(client: TestClient, name: str, email: str, password: str = "StrongPass123!") -> tuple[str, str]:
    res = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    return data["token"], data["student"]["id"]


def test_redact_secrets_scrubs_keys_uris_and_bearer_tokens() -> None:
    sample = (
        "gemini_key=AQ.Ab8RN6FakeKeyValue1234567890 "
        "google_key=AIzaSyFakeGoogleKeyValue1234567890 "
        "mongo=mongodb+srv://adminUser:SuperSecretPass!@cluster0.example.mongodb.net/kp "
        "auth=Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig"
    )
    redacted = redact_secrets(sample)
    assert "AQ.Ab8RN6FakeKeyValue1234567890" not in redacted
    assert "AIzaSyFakeGoogleKeyValue1234567890" not in redacted
    assert "SuperSecretPass!" not in redacted
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig" not in redacted
    assert "mongodb+srv://adminUser:[REDACTED_PWD]@cluster0.example.mongodb.net/kp" in redacted
    assert "Bearer [REDACTED_TOKEN]" in redacted


def test_login_rate_limiter_blocks_after_ten_attempts(tmp_path: Path) -> None:
    reset_rate_limiters()
    app = create_app(_make_security_settings(tmp_path))
    client = TestClient(app)

    _register_student(client, "Alice", "alice@example.com", "CorrectPass123!")

    for _ in range(10):
        res = client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert blocked.status_code == 429
    reset_rate_limiters()


def test_cross_user_isolation_and_unauthenticated_rejection(tmp_path: Path) -> None:
    reset_rate_limiters()
    app = create_app(_make_security_settings(tmp_path))
    client = TestClient(app)

    token_a, id_a = _register_student(client, "Student A", "a@example.com")
    _token_b, id_b = _register_student(client, "Student B", "b@example.com")

    protected_paths = [
        f"/attempts/student/{id_b}",
        f"/profile/{id_b}",
        f"/plan/{id_b}",
        f"/predictions/{id_b}/python-fundamentals?level=beginner",
    ]

    for path in protected_paths:
        unauth = client.get(path)
        assert unauth.status_code == 401

        forbidden = client.get(path, headers={"Authorization": f"Bearer {token_a}"})
        assert forbidden.status_code == 403

    own_attempts = client.get(
        f"/attempts/student/{id_a}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert own_attempts.status_code == 200


def test_untrusted_ml_artifact_path_is_rejected(tmp_path: Path, monkeypatch) -> None:
    outside_path = tmp_path / "external_model.joblib"
    outside_path.write_bytes(b"not-a-safe-pickle")
    # Restrict tempdir in this test so tmp_path is treated as untrusted external path
    monkeypatch.setattr("app.services.ml_service.tempfile.gettempdir", lambda: "C:/nonexistent_temp_dir")
    assert RetentionMLService._is_trusted_artifact_path(outside_path) is False
    service = RetentionMLService(model_path=outside_path)
    assert service.model_loaded is False
    assert "untrusted" in service.model_version.lower()
    assert "refused" in service.status_message.lower()


def test_oversized_request_payload_returns_413(tmp_path: Path) -> None:
    app = create_app(_make_security_settings(tmp_path))
    client = TestClient(app)

    oversized_body = "x" * (1_048_576 + 100)
    res = client.post(
        "/auth/login",
        content=oversized_body,
        headers={"Content-Type": "application/json"},
    )
    assert res.status_code == 413


def test_wildcard_cors_origin_is_stripped(tmp_path: Path) -> None:
    app = create_app(
        _make_security_settings(
            tmp_path,
            allowed_origins=("*", "https://recall-flax-three.vercel.app"),
        )
    )
    cors_middlewares = [m for m in app.user_middleware if m.cls is CORSMiddleware]
    assert len(cors_middlewares) == 1
    origins = cors_middlewares[0].kwargs["allow_origins"]
    assert "*" not in origins
    assert "https://recall-flax-three.vercel.app" in origins


def test_attempt_history_pagination(tmp_path: Path) -> None:
    reset_rate_limiters()
    app = create_app(_make_security_settings(tmp_path))
    client = TestClient(app)

    token, student_id = _register_student(client, "Paginated User", "page@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Empty pagination check + bounds validation
    res = client.get(f"/attempts/student/{student_id}?limit=10&offset=0", headers=headers)
    assert res.status_code == 200
    payload = res.json()
    assert payload["total"] == 0
    assert payload["limit"] == 10
    assert payload["offset"] == 0
    assert payload["attempts"] == []

    invalid_limit = client.get(f"/attempts/student/{student_id}?limit=500", headers=headers)
    assert invalid_limit.status_code == 422
