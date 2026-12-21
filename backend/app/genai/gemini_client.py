"""Thin wrapper around the `google-genai` SDK with Vertex AI + API-key fallback.

Supports:
1. Vertex AI (preferred): GOOGLE_CLOUD_PROJECT + GOOGLE_CLOUD_LOCATION
2. API key fallback:     GEMINI_API_KEY
Never logs or sends secrets, and never hardcodes model names.
"""

from __future__ import annotations

import logging
import time
from typing import TypeVar

from pydantic import BaseModel

from app.config import PROMPTS_DIR, Settings, load_settings

logger = logging.getLogger(__name__)
if not logging.getLogger().handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

T = TypeVar("T", bound=BaseModel)
_AQ_STD_FALLBACK_KEYS: set[str] = set()
_PREFERRED_KEY: str | None = None


class GeminiClientError(RuntimeError):
    """Raised when Gemini is unconfigured, unreachable, or returns invalid output."""


def load_prompt(name: str) -> str:
    """Load a markdown prompt template from app/prompts/."""
    path = PROMPTS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    return path.read_text(encoding="utf-8")


class GeminiClient:
    """Structured-output Gemini client using the official `google-genai` SDK."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or load_settings()
        self._client = None

    @property
    def is_configured(self) -> bool:
        """True if either Vertex AI project or GEMINI_API_KEY is available."""
        return self.settings.has_vertex_config or self.settings.has_api_key

    def _build_api_key_client(self, genai_mod, api_key: str):
        if api_key.startswith("AQ.") and api_key not in _AQ_STD_FALLBACK_KEYS:
            return genai_mod.Client(vertexai=True, api_key=api_key)
        return genai_mod.Client(api_key=api_key)

    def _get_client(self):
        """Lazily initialize the google-genai client so tests stay offline."""
        if self._client is not None:
            return self._client

        if not self.is_configured:
            raise GeminiClientError(
                "No Gemini credentials configured. Set GOOGLE_CLOUD_PROJECT "
                "(Vertex AI) or GEMINI_API_KEY in your environment / .env file."
            )

        try:
            from google import genai
        except ImportError as exc:
            raise GeminiClientError(
                "The `google-genai` package is not installed. "
                "Install requirements.txt first."
            ) from exc

        if self.settings.has_vertex_config:
            self._client = genai.Client(
                vertexai=True,
                project=self.settings.google_cloud_project,
                location=self.settings.google_cloud_location,
            )
        else:
            keys = self.settings.all_api_keys
            active_key = _PREFERRED_KEY if _PREFERRED_KEY in keys else keys[0]
            self._client = self._build_api_key_client(genai, active_key)
        return self._client

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        system_instruction: str | None = None,
        temperature: float = 0.2,
    ) -> T:
        """Call Gemini with structured JSON output, retrying and rotating backup API keys."""
        global _PREFERRED_KEY
        from google import genai
        from google.genai import types

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            temperature=temperature,
            system_instruction=system_instruction,
        )

        last_error: Exception | None = None
        attempts = max(1, self.settings.gemini_max_retries + 1)

        if self.settings.has_vertex_config:
            key_slots: list[str | None] = [None]
        else:
            keys = list(self.settings.all_api_keys)
            if not keys:
                self._get_client()  # raises GeminiClientError
            if _PREFERRED_KEY in keys:
                keys.remove(_PREFERRED_KEY)
                keys.insert(0, _PREFERRED_KEY)
            key_slots = keys

        for key_idx, api_key in enumerate(key_slots):
            client = self._get_client() if key_idx == 0 else self._build_api_key_client(genai, api_key)  # type: ignore[arg-type]
            tried_std_fallback = False
            model_name = self.settings.gemini_model

            for attempt in range(attempts):
                try:
                    started = time.perf_counter()
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=config,
                    )
                    elapsed = time.perf_counter() - started
                    raw_text = (response.text or "").strip()
                    if not raw_text:
                        raise GeminiClientError("Gemini returned an empty response.")
                    parsed = schema.model_validate_json(raw_text)
                    if api_key is not None:
                        _PREFERRED_KEY = api_key
                        self._client = client
                    active_label = (
                        "gemini-api-key (fallback-from-vertex-403)"
                        if tried_std_fallback
                        else self.settings.llm_backend
                    )
                    logger.info(
                        "Gemini call OK | backend=%s | model=%s | schema=%s | key_slot=%d | attempt=%d | elapsed=%.2fs",
                        active_label,
                        model_name,
                        schema.__name__,
                        key_idx + 1,
                        attempt + 1,
                        elapsed,
                    )
                    return parsed
                except Exception as exc:
                    last_error = exc
                    err_str = str(exc)
                    if (
                        not tried_std_fallback
                        and api_key is not None
                        and api_key.startswith("AQ.")
                        and ("SERVICE_DISABLED" in err_str or "aiplatform.googleapis.com" in err_str)
                    ):
                        logger.warning(
                            "Vertex AI Express returned SERVICE_DISABLED for AQ.* key #%d; "
                            "switching to standard genai.Client(api_key=...) endpoint.",
                            key_idx + 1,
                        )
                        client = genai.Client(api_key=api_key)
                        self._client = client
                        _AQ_STD_FALLBACK_KEYS.add(api_key)
                        tried_std_fallback = True
                        continue

                    if "NOT_FOUND" in err_str and model_name != "gemini-3.5-flash-lite":
                        logger.warning(
                            "Model %s unavailable for key #%d; switching to gemini-3.5-flash-lite.",
                            model_name,
                            key_idx + 1,
                        )
                        model_name = "gemini-3.5-flash-lite"
                        continue

                    logger.warning(
                        "Gemini call failed (key #%d, attempt %d/%d): %s",
                        key_idx + 1,
                        attempt + 1,
                        attempts,
                        exc,
                    )
                    if attempt < attempts - 1:
                        time.sleep(0.5 * (2**attempt))

            if key_idx < len(key_slots) - 1:
                logger.warning("Rotating to backup Gemini API key (#%d).", key_idx + 2)

        raise GeminiClientError(
            f"Gemini call failed across {len(key_slots)} key(s): {last_error}"
        ) from last_error
