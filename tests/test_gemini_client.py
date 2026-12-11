"""Tests for Gemini AI client error handling, validation, and mocked structured responses."""

from __future__ import annotations

import concurrent.futures
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from src.config import AppConfig
from src.gemini_client import analyze_resume_with_ai
from src.models import ExtractedResume


def test_gemini_missing_api_key(sample_extracted_resume: ExtractedResume) -> None:
    cfg = AppConfig(gemini_api_key="")
    res = analyze_resume_with_ai(sample_extracted_resume, "Python Developer", cfg)
    assert res.success is False
    assert res.error_type == "missing_key"
    assert "Rule-Based" in res.engine_label


def test_gemini_invalid_api_key(sample_extracted_resume: ExtractedResume) -> None:
    cfg = AppConfig(gemini_api_key="invalid-key-123")
    with patch("src.gemini_client.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("401 API_KEY_INVALID")
        mock_client_cls.return_value = mock_client

        res = analyze_resume_with_ai(sample_extracted_resume, "Python Developer", cfg)
        assert res.success is False
        assert res.error_type == "invalid_key"


def test_gemini_timeout(sample_extracted_resume: ExtractedResume) -> None:
    cfg = AppConfig(gemini_api_key="test-key", gemini_timeout_seconds=1)
    with patch("src.gemini_client.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = concurrent.futures.TimeoutError("timed out")
        mock_client_cls.return_value = mock_client

        res = analyze_resume_with_ai(sample_extracted_resume, "Python Developer", cfg)
        assert res.success is False
        assert res.error_type == "timeout"


def test_gemini_malformed_json_response(sample_extracted_resume: ExtractedResume) -> None:
    cfg = AppConfig(gemini_api_key="test-key")
    with patch("src.gemini_client.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = SimpleNamespace(text="{not valid json")
        mock_client_cls.return_value = mock_client

        res = analyze_resume_with_ai(sample_extracted_resume, "Python Developer", cfg)
        assert res.success is False
        assert res.error_type == "malformed_response"


def test_gemini_successful_mocked_structured_response(sample_extracted_resume: ExtractedResume) -> None:
    cfg = AppConfig(gemini_api_key="valid-mock-key")
    valid_payload = """
    {
      "executive_summary": "Strong Python and FastAPI backend foundation supported by internship ETL work.",
      "candidate_strengths": ["FastAPI & PostgreSQL project", "Internship ETL experience"],
      "improvement_priorities": ["Add Docker Compose deployment README"],
      "additional_skills_detected": ["ETL"],
      "recommended_roles_notes": {"Python Developer": "Strong match with FastAPI and PyTest."},
      "suggested_headline": "Python Backend Developer | FastAPI, PostgreSQL, Docker",
      "improved_summary": "Python Developer with FastAPI project delivery and FinStack internship experience.",
      "project_improvements": [],
      "ats_observations": ["Clean single-column headings."]
    }
    """
    with patch("src.gemini_client.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = SimpleNamespace(text=valid_payload)
        mock_client_cls.return_value = mock_client

        res = analyze_resume_with_ai(sample_extracted_resume, "Python Developer", cfg)
        assert res.success is True
        assert res.data is not None
        assert "Python" in res.data.suggested_headline
        assert "Gemini AI" in res.engine_label
