"""Offline unit tests for GeminiClient initialization branches."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from app.config import Settings
from app.genai.gemini_client import GeminiClient


def _make_settings(
    project: str | None = None,
    location: str = "us-central1",
    api_key: str | None = None,
    api_keys: tuple[str, ...] = (),
) -> Settings:
    return Settings(
        gemini_model="gemini-2.5-flash",
        google_cloud_project=project,
        google_cloud_location=location,
        gemini_api_key=api_key,
        gemini_api_keys=api_keys,
        gemini_timeout_seconds=30,
        gemini_max_retries=0,
        db_path=Path("data/test.db"),
        ml_model_path=Path("missing.joblib"),
        ml_metrics_path=Path("missing.json"),
        allowed_origins=("http://localhost:5173",),
        seed_demo_data=False,
        target_recall_threshold=0.70,
        default_initial_stability=8.0,
        min_stability_days=1.0,
        max_stability_days=180.0,
    )


def test_aq_api_key_uses_vertexai_true() -> None:
    settings = _make_settings(api_key="AQ.test-express-key")
    client = GeminiClient(settings)
    mock_genai = MagicMock()

    with patch.dict("sys.modules", {"google": MagicMock(genai=mock_genai), "google.genai": mock_genai}):
        client._get_client()

    mock_genai.Client.assert_called_once_with(vertexai=True, api_key="AQ.test-express-key")
    assert settings.llm_backend == "vertex-ai-api-key"


def test_standard_api_key_uses_default_client() -> None:
    settings = _make_settings(api_key="AIzaStandardKey123")
    client = GeminiClient(settings)
    mock_genai = MagicMock()

    with patch.dict("sys.modules", {"google": MagicMock(genai=mock_genai), "google.genai": mock_genai}):
        client._get_client()

    mock_genai.Client.assert_called_once_with(api_key="AIzaStandardKey123")
    assert settings.llm_backend == "gemini-api-key"


def test_vertex_project_uses_project_and_location() -> None:
    settings = _make_settings(project="my-gcp-project", location="us-central1")
    client = GeminiClient(settings)
    mock_genai = MagicMock()

    with patch.dict("sys.modules", {"google": MagicMock(genai=mock_genai), "google.genai": mock_genai}):
        client._get_client()

    mock_genai.Client.assert_called_once_with(
        vertexai=True,
        project="my-gcp-project",
        location="us-central1",
    )
    assert settings.llm_backend == "vertex-ai (my-gcp-project/us-central1)"


def test_rotates_to_backup_api_key_on_failure() -> None:
    from pydantic import BaseModel

    class DummyOut(BaseModel):
        ok: bool

    settings = _make_settings(api_key="AIzaPrimaryExpired", api_keys=("AIzaBackupWorking",))
    client = GeminiClient(settings)

    bad_inner = MagicMock()
    bad_inner.models.generate_content.side_effect = RuntimeError("401 API_KEY_INVALID")
    good_inner = MagicMock()
    good_inner.models.generate_content.return_value = MagicMock(text='{"ok": true}')

    mock_genai = MagicMock()
    mock_genai.Client.side_effect = [bad_inner, good_inner]
    mock_types = MagicMock()

    with patch.dict(
        "sys.modules",
        {
            "google": MagicMock(genai=mock_genai),
            "google.genai": mock_genai,
            "google.genai.types": mock_types,
        },
    ):
        res = client.generate_structured("ping", DummyOut)

    assert res.ok is True
    assert mock_genai.Client.call_count == 2
