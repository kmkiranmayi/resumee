"""Tests for environment-backed application configuration."""

from __future__ import annotations

from pathlib import Path

from src import config


def test_load_config_reads_key_added_to_project_env_after_import(
    tmp_path: Path, monkeypatch
) -> None:
    (tmp_path / ".env").write_text("GEMINI_API_KEY=local-test-key\n", encoding="utf-8")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    loaded = config.load_config()

    assert loaded.is_gemini_configured
    assert loaded.gemini_api_key == "local-test-key"

    (tmp_path / ".env").write_text("GEMINI_API_KEY=updated-test-key\n", encoding="utf-8")
    assert config.load_config().gemini_api_key == "updated-test-key"


def test_load_config_prefers_nonempty_process_environment(
    tmp_path: Path, monkeypatch
) -> None:
    (tmp_path / ".env").write_text("GEMINI_API_KEY=file-test-key\n", encoding="utf-8")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", "environment-test-key")

    loaded = config.load_config()

    assert loaded.gemini_api_key == "environment-test-key"


def test_mask_secret_never_reveals_secret_fragments() -> None:
    assert config.mask_secret("sensitive-test-key") == "Configured"
    assert config.mask_secret("") == "Not configured"
