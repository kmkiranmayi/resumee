"""Application configuration and environment management."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "app_data.db"
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB upload limit
ALLOWED_EXTENSIONS = {"pdf", "docx"}

def _parse_bool(value: Optional[str], default: bool = True) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "enabled"}


def _environment_value(name: str, file_values: dict[str, Optional[str]]) -> str:
    """Prefer a non-empty process variable, then use the current project .env value."""
    process_value = os.getenv(name, "")
    return process_value.strip() or (file_values.get(name) or "").strip()


def mask_secret(secret: Optional[str]) -> str:
    """Return configuration status without revealing any part of a secret."""
    return "Configured" if secret and secret.strip() else "Not configured"


@dataclass(frozen=True)
class AppConfig:
    """Immutable runtime configuration loaded from environment and session overrides."""

    gemini_api_key: str = ""
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    jobicy_api_enabled: bool = True
    app_env: str = "development"
    db_path: Path = DEFAULT_DB_PATH
    gemini_model: str = "gemini-3.5-flash"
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
    env_path = BASE_DIR / ".env"
    file_values = dotenv_values(env_path)

    gemini_key = (
        gemini_override
        if gemini_override is not None and gemini_override.strip()
        else _environment_value("GEMINI_API_KEY", file_values)
    ).strip()

    adzuna_id = (
        adzuna_id_override
        if adzuna_id_override is not None and adzuna_id_override.strip()
        else _environment_value("ADZUNA_APP_ID", file_values)
    ).strip()

    adzuna_key = (
        adzuna_key_override
        if adzuna_key_override is not None and adzuna_key_override.strip()
        else _environment_value("ADZUNA_APP_KEY", file_values)
    ).strip()

    jobicy_enabled = (
        jobicy_override
        if jobicy_override is not None
        else _parse_bool(_environment_value("JOBICY_API_ENABLED", file_values), default=True)
    )

    app_env = _environment_value("APP_ENV", file_values) or "development"
    db_path_env = _environment_value("APP_DB_PATH", file_values)
    db_path = db_path_override or (Path(db_path_env) if db_path_env else DEFAULT_DB_PATH)

    return AppConfig(
        gemini_api_key=gemini_key,
        adzuna_app_id=adzuna_id,
        adzuna_app_key=adzuna_key,
        jobicy_api_enabled=jobicy_enabled,
        app_env=app_env,
        db_path=db_path,
    )
