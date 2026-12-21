"""Quick pre-demo connectivity check for Gemini (Vertex AI or API key).

Makes one tiny structured JSON call and prints backend, model, latency, and OK/FAIL.

Usage:
    python -m scripts.check_gemini
"""

from __future__ import annotations

import sys
import time

from pydantic import BaseModel

from app.config import load_settings
from app.genai.gemini_client import GeminiClient, GeminiClientError


class PingResponse(BaseModel):
    ok: bool
    reply: str


def main() -> int:
    settings = load_settings()
    client = GeminiClient(settings)
    print(f"Backend: {settings.llm_backend}")
    print(f"Model:   {settings.gemini_model}")

    started = time.perf_counter()
    try:
        result = client.generate_structured(
            prompt='Return JSON with ok=true and reply="ready".',
            schema=PingResponse,
            temperature=0.0,
        )
        elapsed = time.perf_counter() - started
        print(f"Latency: {elapsed:.2f}s")
        print(f"Status:  OK (ok={result.ok}, reply={result.reply!r})")
        return 0
    except (GeminiClientError, Exception) as exc:
        elapsed = time.perf_counter() - started
        print(f"Latency: {elapsed:.2f}s")
        print(f"Status:  FAIL")
        print(f"Error:   {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
