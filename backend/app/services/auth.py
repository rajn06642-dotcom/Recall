"""JWT authentication + PBKDF2-SHA256 password hashing (stdlib + PyJWT)."""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.repository import get_student_by_id

logger = logging.getLogger(__name__)

_ALGORITHM = "HS256"
_PBKDF2_ROUNDS = 310_000
_bearer = HTTPBearer(auto_error=False)

# Ephemeral runtime secret for local dev/tests only — override via JWT_SECRET env var in production!
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)
_WARNED_MISSING_SECRET = False


def _jwt_secret() -> str:
    global _WARNED_MISSING_SECRET
    secret = (os.getenv("JWT_SECRET") or "").strip()
    if not secret:
        if not _WARNED_MISSING_SECRET:
            _WARNED_MISSING_SECRET = True
            if os.getenv("RENDER") or os.getenv("K_SERVICE") or os.getenv("ENVIRONMENT") == "production":
                logger.error("JWT_SECRET is not set in production; using ephemeral per-process key.")
            else:
                logger.warning("JWT_SECRET is not set; using ephemeral per-process dev key.")
        return _EPHEMERAL_DEV_SECRET
    return secret


def hash_password(password: str) -> str:
    """Hash a password with a per-user random salt using PBKDF2-HMAC-SHA256."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${_PBKDF2_ROUNDS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2 hash in constant time."""
    try:
        algo, rounds_str, salt, expected_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(rounds_str)
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def create_access_token(student_id: str, email: str, expires_hours: int = 24 * 7) -> str:
    """Issue a signed HS256 JWT identifying the student."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": student_id,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=expires_hours)).timestamp()),
    }
    return jwt.encode(payload, _jwt_secret(), algorithm=_ALGORITHM)


def get_current_student(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict[str, str]:
    """Validate Bearer JWT and return `{id, name, email}`."""
    if not creds or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        payload = jwt.decode(creds.credentials, _jwt_secret(), algorithms=[_ALGORITHM])
        student_id = str(payload.get("sub", ""))
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
        ) from exc

    student = get_student_by_id(request.app.state.settings.db_path, student_id)
    if not student:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student account no longer exists.",
        )
    return {"id": student["id"], "name": student["name"], "email": student["email"]}


def ensure_student_owner(path_student_id: str, current_student: dict[str, str]) -> None:
    """Enforce 403 Forbidden if token student differs from path student_id."""
    if path_student_id != current_student["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to another student's data.",
        )
