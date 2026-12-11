"""Application configuration and environment management."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "app_data.db"
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB upload limit
ALLOWED_EXTENSIONS = {"pdf", "docx"}

# Load .env once at import time if present (never override explicit OS env vars)
load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)


def _parse_bool(value: Optional[str], default: bool = True) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "enabled"}


def mask_secret(secret: Optional[str]) -> str:
    """Return a masked representation of a secret suitable for UI display."""
    if not secret:
        return "Not configured"
    clean = secret.strip()
    if len(clean) <= 8:
        return "••••" + clean[-2:] if len(clean) > 2 else "••••"
    return f"{clean[:4]}••••{clean[-4:]}"


@dataclass(frozen=True)
class AppConfig:
    """Immutable runtime configuration loaded from environment and session overrides."""

    gemini_api_key: str = ""
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    jobicy_api_enabled: bool = True
    app_env: str = "development"
    db_path: Path = DEFAULT_DB_PATH
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: int = 30
    job_api_timeout_seconds: int = 12

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def is_adzuna_configured(self) -> bool:
        return bool(self.adzuna_app_id.strip() and self.adzuna_app_key.strip())


def load_config(
    gemini_override: Optional[str] = None,
    adzuna_id_override: Optional[str] = None,
    adzuna_key_override: Optional[str] = None,
    jobicy_override: Optional[bool] = None,
    db_path_override: Optional[Path] = None,
) -> AppConfig:
    """Load configuration from environment variables with optional session overrides."""
    load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)

    gemini_key = (
        gemini_override
        if gemini_override is not None and gemini_override.strip()
        else os.getenv("GEMINI_API_KEY", "")
    ).strip()

    adzuna_id = (
        adzuna_id_override
        if adzuna_id_override is not None and adzuna_id_override.strip()
        else os.getenv("ADZUNA_APP_ID", "")
    ).strip()

    adzuna_key = (
        adzuna_key_override
        if adzuna_key_override is not None and adzuna_key_override.strip()
        else os.getenv("ADZUNA_APP_KEY", "")
    ).strip()

    jobicy_enabled = (
        jobicy_override
        if jobicy_override is not None
        else _parse_bool(os.getenv("JOBICY_API_ENABLED"), default=True)
    )

    app_env = os.getenv("APP_ENV", "development").strip() or "development"
    db_path_env = os.getenv("APP_DB_PATH", "").strip()
    db_path = db_path_override or (Path(db_path_env) if db_path_env else DEFAULT_DB_PATH)

    return AppConfig(
        gemini_api_key=gemini_key,
        adzuna_app_id=adzuna_id,
        adzuna_app_key=adzuna_key,
        jobicy_api_enabled=jobicy_enabled,
        app_env=app_env,
        db_path=db_path,
    )
