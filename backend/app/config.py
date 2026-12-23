"""Production-ready configuration loaded exclusively from environment variables.

Required/supported env vars:
- GEMINI_API_KEY or GOOGLE_CLOUD_PROJECT (+ GOOGLE_CLOUD_LOCATION)
- GEMINI_MODEL (default: gemini-2.5-flash)
- ALLOWED_ORIGINS (comma-separated CORS origins; also reads legacy CORS_ORIGINS)
- DATABASE_PATH (default: data/retention.db)
- SEED_DEMO_DATA (true/false; seeds demo topics on startup when DB is empty)
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent
APP_DIR = Path(__file__).resolve().parent
PROMPTS_DIR = APP_DIR / "genai" / "prompts"

# Load .env from project root or backend/ (does not override platform env vars)
load_dotenv(PROJECT_ROOT / ".env", override=False)
load_dotenv(BACKEND_ROOT / ".env", override=False)


def _resolve_ml_artifact(filename: str) -> Path:
    """Resolve authoritative `ml/artifacts` first, falling back to `backend/ml/artifacts` in containers."""
    repo_candidate = PROJECT_ROOT / "ml" / "artifacts" / filename
    if repo_candidate.exists():
        return repo_candidate
    return BACKEND_ROOT / "ml" / "artifacts" / filename


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    """Application settings resolved from environment variables."""

    # Gemini / Vertex AI
    gemini_model: str
    google_cloud_project: str | None
    google_cloud_location: str
    gemini_api_key: str | None
    gemini_timeout_seconds: int
    gemini_max_retries: int

    # Storage & ML artifacts
    db_path: Path
    ml_model_path: Path
    ml_metrics_path: Path

    # Startup & CORS
    allowed_origins: tuple[str, ...]
    seed_demo_data: bool

    # Retention defaults (heuristic parameters)
    target_recall_threshold: float
    default_initial_stability: float
    min_stability_days: float
    max_stability_days: float
    gemini_api_keys: tuple[str, ...] = ()
    mongodb_uri: str | None = None
    mongodb_db_name: str = "recall_db"
    google_client_id: str | None = None

    @property
    def all_api_keys(self) -> tuple[str, ...]:
        seen: list[str] = []
        for k in (self.gemini_api_key, *self.gemini_api_keys):
            clean = (k or "").strip()
            if clean and clean not in seen:
                seen.append(clean)
        return tuple(seen)

    @property
    def has_vertex_config(self) -> bool:
        return bool(self.google_cloud_project)

    @property
    def has_api_key(self) -> bool:
        return bool(self.all_api_keys)

    @property
    def llm_backend(self) -> str:
        if self.has_vertex_config:
            return f"vertex-ai ({self.google_cloud_project}/{self.google_cloud_location})"
        keys = self.all_api_keys
        if keys:
            if keys[0].startswith("AQ."):
                return "vertex-ai-api-key"
            return "gemini-api-key"
        return "offline-fallback"


def load_settings() -> Settings:
    """Read current environment variables into a Settings object."""
    db_env = os.getenv("DATABASE_PATH")
    if db_env:
        raw_db = Path(db_env)
        db_path = raw_db if raw_db.is_absolute() else PROJECT_ROOT / raw_db
    else:
        db_path = PROJECT_ROOT / "data" / "retention.db"

    model_env = os.getenv("ML_MODEL_PATH")
    ml_model_path = Path(model_env) if model_env else _resolve_ml_artifact("model.joblib")

    metrics_env = os.getenv("ML_METRICS_PATH")
    ml_metrics_path = Path(metrics_env) if metrics_env else _resolve_ml_artifact("metrics.json")

    origins_env = os.getenv(
        "ALLOWED_ORIGINS",
        os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"),
    )
    allowed_origins = tuple(o.strip().rstrip("/") for o in origins_env.split(",") if o.strip())

    keys_env = os.getenv("GEMINI_API_KEYS", "")
    extra_keys = tuple(k.strip() for k in keys_env.split(",") if k.strip())
    primary_key = (os.getenv("GEMINI_API_KEY") or "").strip() or (extra_keys[0] if extra_keys else None)

    settings = Settings(
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        google_cloud_project=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
        google_cloud_location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
        gemini_api_key=primary_key,
        gemini_api_keys=extra_keys,
        gemini_timeout_seconds=max(5, int(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))),
        gemini_max_retries=max(0, int(os.getenv("GEMINI_MAX_RETRIES", "2"))),
        db_path=db_path,
        ml_model_path=ml_model_path,
        ml_metrics_path=ml_metrics_path,
        allowed_origins=allowed_origins,
        seed_demo_data=_parse_bool(os.getenv("SEED_DEMO_DATA"), default=False),
        target_recall_threshold=float(os.getenv("TARGET_RECALL_THRESHOLD", "0.70")),
        default_initial_stability=float(os.getenv("DEFAULT_INITIAL_STABILITY", "8.0")),
        min_stability_days=float(os.getenv("MIN_STABILITY_DAYS", "1.0")),
        max_stability_days=float(os.getenv("MAX_STABILITY_DAYS", "180.0")),
        mongodb_uri=(os.getenv("MONGODB_URI") or "").strip() or None,
        mongodb_db_name=(os.getenv("MONGODB_DB_NAME") or "recall_db").strip() or "recall_db",
        google_client_id=(os.getenv("GOOGLE_CLIENT_ID") or "").strip() or None,
    )
    if not (0.0 < settings.target_recall_threshold < 1.0):
        raise ValueError("TARGET_RECALL_THRESHOLD must be strictly between 0 and 1.")
    if settings.min_stability_days <= 0 or settings.min_stability_days > settings.max_stability_days:
        raise ValueError("MIN_STABILITY_DAYS must be > 0 and <= MAX_STABILITY_DAYS.")
    return settings
