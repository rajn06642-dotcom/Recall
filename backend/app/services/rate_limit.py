"""Thread-safe in-memory sliding-window rate limiter & secret redaction filter."""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status

_SECRET_PATTERNS = (
    re.compile(r"(AQ\.[A-Za-z0-9_\-]{10,})"),
    re.compile(r"(AIza[0-9A-Za-z_\-]{15,})"),
    re.compile(r"(mongodb(?:\+srv)?://[^:\s]+:)([^@\s]+)(@)"),
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-_\.]{16,}", re.IGNORECASE),
)


def redact_secrets(text: str) -> str:
    """Redact API keys, MongoDB passwords, and Bearer tokens from log/error strings."""
    out = str(text or "")
    out = _SECRET_PATTERNS[0].sub("[REDACTED_AQ_KEY]", out)
    out = _SECRET_PATTERNS[1].sub("[REDACTED_AI_KEY]", out)
    out = _SECRET_PATTERNS[2].sub(r"\1[REDACTED_PWD]\3", out)
    out = _SECRET_PATTERNS[3].sub(r"\1[REDACTED_TOKEN]", out)
    return out


class RedactSecretsFilter(logging.Filter):
    """Logging filter that scrubs credentials from all log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            record.args = tuple(redact_secrets(a) if isinstance(a, str) else a for a in record.args)
        return True


class SlidingWindowLimiter:
    """Simple per-key sliding-window rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check_and_record(self, key: str, detail: str = "Too many requests. Please slow down.") -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail,
                    headers={"Retry-After": str(self.window_seconds)},
                )
            q.append(now)

    def clear_key(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def clear_all(self) -> None:
        with self._lock:
            self._hits.clear()


LOGIN_LIMITER = SlidingWindowLimiter(max_requests=10, window_seconds=300)
AI_LIMITER = SlidingWindowLimiter(max_requests=40, window_seconds=60)


def reset_rate_limiters() -> None:
    LOGIN_LIMITER.clear_all()
    AI_LIMITER.clear_all()
