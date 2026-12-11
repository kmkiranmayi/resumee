"""Tests for the Live AI Video Interview engine: question generation, telemetry, multimodal/text evaluation, and scorecard."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from src.config import AppConfig
from src.interview_engine import (
    compute_delivery_telemetry,
    evaluate_interview_answer,
    format_interview_transcript_markdown,
    generate_interview_questions,
    summarize_interview_session,
)
from src.models import ExtractedResume, InterviewQuestion


def test_generate_resume_grounded_questions_rule_based(sample_extracted_resume: ExtractedResume) -> None:
    questions, engine, fb = generate_interview_questions(
        target_role="Python Developer",
        interview_type="Mixed (Full Mock Interview)",
        difficulty="Entry / Junior",
        count=5,
        config=AppConfig(gemini_api_key=""),
        resume=sample_extracted_resume,
        use_ai=False,
    )
    assert len(questions) == 5
    assert "Rule-Based" in engine
    assert fb is None
    assert any("FastAPI" in q.prompt or "Python" in q.prompt for q in questions)


def test_generate_questions_mocked_gemini(sample_extracted_resume: ExtractedResume) -> None:
    cfg = AppConfig(gemini_api_key="mock-key")
    payload = """
    {
      "questions": [
        {"category": "Introduction", "prompt": "Tell me about your FastAPI experience.", "expected_topics": ["FastAPI", "Python"], "follow_up_hint": "Why FastAPI?"},
        {"category": "Technical", "prompt": "How does JWT authentication work?", "expected_topics": ["JWT", "expiry"], "follow_up_hint": "How do you refresh tokens?"},
        {"category": "Behavioral", "prompt": "Describe an optimization from FinStack Labs.", "expected_topics": ["SQL", "runtime"], "follow_up_hint": "How did you verify it?"}
      ]
    }
    """
    with patch("src.gemini_client.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = SimpleNamespace(text=payload)
        mock_client_cls.return_value = mock_client

        questions, engine, fb = generate_interview_questions(
            target_role="Python Developer",
            interview_type="Mixed (Full Mock Interview)",
            difficulty="Entry / Junior",
            count=3,
            config=cfg,
            resume=sample_extracted_resume,
            use_ai=True,
        )
    assert len(questions) == 3
    assert "Gemini AI" in engine
    assert fb is None
    assert questions[0].prompt.startswith("Tell me about")


def test_delivery_telemetry_wpm_fillers_and_camera() -> None:
    transcript = "Um I basically built a FastAPI backend, you know, with PostgreSQL and uh Docker and tested it using PyTest."
    tel = compute_delivery_telemetry(
        transcript=transcript,
        duration_sec=10.0,
        camera_active=True,
        mic_active=True,
        lighting_score=8.5,
        presence_score=8.0,
    )
    assert tel.word_count >= 16
    assert tel.speaking_wpm > 90.0
    assert tel.filler_word_count >= 3
    assert tel.camera_active is True
    assert tel.lighting_score == 8.5


def test_evaluate_answer_rule_based_and_summary() -> None:
    q = InterviewQuestion(
        question_id="q-1",
        index=1,
        category="Technical",
        prompt="How do you design a FastAPI endpoint with validation and unit tests?",
        expected_topics=["FastAPI", "validation", "pydantic", "pytest"],
        difficulty="Entry / Junior",
        follow_up_hint="How would you mock the DB?",
    )
    ans = (
        "In my project, the situation required strict input validation. I built a FastAPI router using Pydantic schemas "
        "and wrote PyTest unit tests, which resulted in reliable error handling."
    )
    tel = compute_delivery_telemetry(ans, duration_sec=15.0, camera_active=True, mic_active=True, lighting_score=8.0, presence_score=8.0)
    ev, fb = evaluate_interview_answer(q, ans, "Python Developer", tel, config=AppConfig(), use_ai=False)

    assert fb is None
    assert ev.technical_score >= 7.0
    assert ev.overall_score >= 6.5
    assert ev.follow_up_question == "How would you mock the DB?"

    summary = summarize_interview_session("Priya Sharma", "Python Developer", "Technical Round", "Entry / Junior", [ev])
    assert summary.overall_score == ev.overall_score
    assert summary.readiness_verdict in {"Strong Hire Signal", "Interview Ready", "Developing — Practice Recommended", "Needs Preparation"}
    md = format_interview_transcript_markdown(summary)
    assert "Priya Sharma" in md
    assert "Technical Accuracy" in md


def test_evaluate_answer_mocked_gemini_multimodal_audio_and_fallback(
    sample_extracted_resume: ExtractedResume,
) -> None:
    q = InterviewQuestion(
        question_id="q-2",
        index=1,
        category="Technical",
        prompt="Explain JWT authentication.",
        expected_topics=["JWT", "token"],
        difficulty="Entry / Junior",
    )
    tel = compute_delivery_telemetry("", duration_sec=20.0, camera_active=True, mic_active=True, lighting_score=8.0, presence_score=8.0)
    cfg = AppConfig(gemini_api_key="mock-key")

    ai_json = """
    {
      "transcribed_answer": "JWT signs claims with a secret or keypair and carries an expiration timestamp.",
      "technical_score": 8.5,
      "communication_score": 8.0,
      "structure_score": 7.5,
      "strengths": ["Clear explanation of token signing and expiry"],
      "improvements": ["Mention refresh token rotation"],
      "missing_concepts": ["refresh tokens"],
      "coaching_tip": "Briefly contrast stateless JWTs vs server sessions.",
      "sample_strong_answer": "A JWT contains header, payload, and signature...",
      "follow_up_question": "Where should a browser store tokens safely?"
    }
    """
    with patch("src.gemini_client.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = SimpleNamespace(text=ai_json)
        mock_client_cls.return_value = mock_client

        ev, fb = evaluate_interview_answer(
            q,
            "",
            "Backend Developer",
            tel,
            config=cfg,
            audio_bytes=b"RIFFfakewav",
            use_ai=True,
            resume=sample_extracted_resume,
            previous_answers=[("Earlier question", "Earlier answer detail")],
        )
        prompt = mock_client.models.generate_content.call_args.kwargs["contents"][0]
    assert fb is None
    assert "Gemini AI" in ev.engine_mode
    assert "JWT signs claims" in ev.transcript
    assert ev.follow_up_question == "Where should a browser store tokens safely?"
    assert "FastAPI Task & Auth Backend" in prompt
    assert "Earlier question" in prompt
    assert "Earlier answer detail" in prompt

    # Verify graceful fallback on API failure
    with patch("src.gemini_client.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED")
        mock_client_cls.return_value = mock_client

        ev_fb, fb_msg = evaluate_interview_answer(
            q, "JWT uses signed tokens.", "Backend Developer", tel, config=cfg, use_ai=True
        )
    assert fb_msg is not None
    assert "quota" in fb_msg.lower()
    assert "Rule-Based" in ev_fb.engine_mode
