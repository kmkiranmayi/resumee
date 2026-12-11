"""Google Gemini AI integration using the official google-genai SDK with strict validation and fallback."""

from __future__ import annotations

import concurrent.futures
import json
import re
from dataclasses import dataclass
from typing import Any, Dict, Generic, List, Optional, Tuple, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, Field, ValidationError

from src.config import AppConfig
from src.models import (
    AIAnalysisResult,
    BeforeAfterRewrite,
    ExtractedResume,
    JobListing,
)

T = TypeVar("T", bound=BaseModel)

FALLBACK_MODELS: List[str] = [
    "gemini-3.5-flash",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
]


@dataclass
class AICallResult(Generic[T]):
    """Standard wrapper distinguishing AI-generated results from rule-based fallback."""

    success: bool
    data: Optional[T] = None
    model_used: Optional[str] = None
    engine_label: str = "Rule-Based Fallback"
    error_type: Optional[str] = None
    error_message: Optional[str] = None


class AISkillsPayload(BaseModel):
    skills_detected: List[str] = Field(default_factory=list)
    skill_notes: Dict[str, str] = Field(default_factory=dict)


class AICareerRecommendationsPayload(BaseModel):
    top_roles: List[str] = Field(default_factory=list)
    rationale_by_role: Dict[str, str] = Field(default_factory=dict)


class AISkillGapPayload(BaseModel):
    target_role: str
    priority_gaps: List[str] = Field(default_factory=list)
    learning_steps: List[str] = Field(default_factory=list)
    project_ideas: List[str] = Field(default_factory=list)


class AIJobMatchPayload(BaseModel):
    fit_summary: str
    aligned_qualifications: List[str] = Field(default_factory=list)
    gaps_to_address: List[str] = Field(default_factory=list)


class AIImprovementsPayload(BaseModel):
    suggested_headline: str = ""
    improved_summary: str = ""
    project_rewrites: List[BeforeAfterRewrite] = Field(default_factory=list)
    priority_actions: List[str] = Field(default_factory=list)


class AIInterviewQuestionItem(BaseModel):
    category: str = "Technical"
    prompt: str
    expected_topics: List[str] = Field(default_factory=list)
    follow_up_hint: str = ""


class AIInterviewQuestionsPayload(BaseModel):
    questions: List[AIInterviewQuestionItem] = Field(default_factory=list)


class AIAnswerEvaluationPayload(BaseModel):
    transcribed_answer: str = ""
    technical_score: float = 6.0
    communication_score: float = 6.0
    structure_score: float = 6.0
    strengths: List[str] = Field(default_factory=list)
    improvements: List[str] = Field(default_factory=list)
    missing_concepts: List[str] = Field(default_factory=list)
    coaching_tip: str = ""
    sample_strong_answer: str = ""
    follow_up_question: str = ""


def _classify_exception(exc: Exception) -> tuple[str, str]:
    """Map SDK/network exceptions into clear, user-friendly error categories."""
    msg = str(exc)
    low = msg.lower()

    if isinstance(exc, (TimeoutError, concurrent.futures.TimeoutError)) or "timeout" in low or "timed out" in low:
        return (
            "timeout",
            "Gemini API request timed out. Falling back to the rule-based analysis engine.",
        )
    if "api_key_invalid" in low or "api key not valid" in low or "401" in low or "403" in low or "permission_denied" in low or "unauthorized" in low:
        return (
            "invalid_key",
            "Gemini API key appears invalid or lacks permission. Verify GEMINI_API_KEY in .env or Settings.",
        )
    if "429" in low or "resource_exhausted" in low or "quota" in low or "rate limit" in low:
        return (
            "quota_exceeded",
            "Gemini API quota or rate limit exceeded. Using the rule-based analysis engine instead.",
        )
    if "404" in low or "not_found" in low or "model" in low and ("not found" in low or "unsupported" in low):
        return (
            "model_unavailable",
            "Requested Gemini model is unavailable for this API key/region.",
        )
    if "connection" in low or "dns" in low or "getaddrinfo" in low or "network" in low or "ssl" in low:
        return (
            "network_error",
            "Network error while contacting Gemini API. Check internet connectivity; using rule-based analysis.",
        )
    return (
        "api_error",
        f"Gemini API error ({type(exc).__name__}). Using rule-based analysis.",
    )


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _invoke_structured_gemini(
    prompt: Any,
    schema_cls: Type[T],
    config: AppConfig,
) -> AICallResult[T]:
    """Call Gemini with structured JSON output, timeout enforcement, and Pydantic validation."""
    if not config.is_gemini_configured:
        return AICallResult(
            success=False,
            engine_label="Rule-Based Engine",
            error_type="missing_key",
            error_message="GEMINI_API_KEY is not configured. Running with the rule-based engine.",
        )

    models_to_try = [config.gemini_model] + [
        m for m in FALLBACK_MODELS if m != config.gemini_model
    ]

    last_error_type = "api_error"
    last_error_msg = "Gemini request failed."

    for model_name in models_to_try:
        try:
            client = genai.Client(
                api_key=config.gemini_api_key,
                http_options=types.HttpOptions(timeout=config.gemini_timeout_seconds * 1000),
            )

            gen_config = types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
                response_schema=schema_cls,
            )

            def _call() -> Any:
                return client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=gen_config,
                )

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(_call)
                response = future.result(timeout=config.gemini_timeout_seconds + 2)

            raw_text = getattr(response, "text", None)
            if not raw_text:
                return AICallResult(
                    success=False,
                    model_used=model_name,
                    engine_label="Rule-Based Fallback",
                    error_type="malformed_response",
                    error_message="Gemini returned an empty response. Falling back to rule-based analysis.",
                )

            cleaned_json = _strip_json_fences(raw_text)
            parsed_obj = json.loads(cleaned_json)
            validated = schema_cls.model_validate(parsed_obj)

            return AICallResult(
                success=True,
                data=validated,
                model_used=model_name,
                engine_label=f"Gemini AI ({model_name})",
            )

        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            return AICallResult(
                success=False,
                model_used=model_name,
                engine_label="Rule-Based Fallback",
                error_type="malformed_response",
                error_message=f"Gemini returned malformed JSON that failed schema validation: {exc}",
            )
        except Exception as exc:
            err_type, err_msg = _classify_exception(exc)
            last_error_type, last_error_msg = err_type, err_msg
            if err_type == "model_unavailable":
                continue
            return AICallResult(
                success=False,
                model_used=model_name,
                engine_label="Rule-Based Fallback",
                error_type=err_type,
                error_message=err_msg,
            )

    return AICallResult(
        success=False,
        engine_label="Rule-Based Fallback",
        error_type=last_error_type,
        error_message=last_error_msg,
    )


def _resume_context_snippet(resume: ExtractedResume, max_chars: int = 6000) -> str:
    return resume.raw_text[:max_chars]


def analyze_resume_with_ai(
    resume: ExtractedResume,
    target_role: str,
    config: AppConfig,
) -> AICallResult[AIAnalysisResult]:
    """Perform structured Gemini analysis strictly grounded in extracted resume text."""
    prompt = (
        "You are a senior technical recruiter and resume evaluator.\n"
        "STRICT RULES:\n"
        "1. Base every observation ONLY on the provided resume text.\n"
        "2. NEVER invent work experience, internships, certifications, projects, or numerical metrics.\n"
        "3. Return valid JSON matching the requested schema.\n\n"
        f"Target Role: {target_role}\n"
        f"Candidate Name: {resume.candidate_name}\n"
        "Resume Text:\n"
        f"\"\"\"\n{_resume_context_snippet(resume)}\n\"\"\""
    )
    return _invoke_structured_gemini(prompt, AIAnalysisResult, config)


def extract_skills_with_ai(
    resume: ExtractedResume,
    config: AppConfig,
) -> AICallResult[AISkillsPayload]:
    """Extract additional skill nuances from resume text using Gemini."""
    prompt = (
        "Extract technical skills explicitly mentioned in the resume text below. "
        "Do NOT infer skills that are not present.\n\n"
        f"Resume Text:\n\"\"\"\n{_resume_context_snippet(resume)}\n\"\"\""
    )
    return _invoke_structured_gemini(prompt, AISkillsPayload, config)


def recommend_careers_with_ai(
    resume: ExtractedResume,
    config: AppConfig,
) -> AICallResult[AICareerRecommendationsPayload]:
    """Generate AI role fit notes grounded in actual resume content."""
    prompt = (
        "Recommend suitable software/data/cloud/security career roles based strictly on "
        "the candidate's actual projects, skills, and education below. Do not fabricate credentials.\n\n"
        f"Resume Text:\n\"\"\"\n{_resume_context_snippet(resume)}\n\"\"\""
    )
    return _invoke_structured_gemini(prompt, AICareerRecommendationsPayload, config)


def rewrite_resume_sections_with_ai(
    resume: ExtractedResume,
    target_role: str,
    config: AppConfig,
) -> AICallResult[AIImprovementsPayload]:
    """Rewrite summary and project bullets clearly without inventing metrics or experience."""
    prompt = (
        f"Improve the resume summary and project bullets for a {target_role} application.\n"
        "CRITICAL RULE: Never invent metrics, percentages, employers, or outcomes not present in the source.\n\n"
        f"Summary:\n{resume.summary_text}\n\n"
        f"Projects:\n" + "\n".join(f"- {p}" for p in resume.projects[:5]) + "\n\n"
        f"Experience/Internships:\n" + "\n".join(f"- {e}" for e in (resume.work_experience + resume.internships)[:5])
    )
    return _invoke_structured_gemini(prompt, AIImprovementsPayload, config)


def analyze_skill_gap_with_ai(
    resume: ExtractedResume,
    target_role: str,
    config: AppConfig,
) -> AICallResult[AISkillGapPayload]:
    """Generate tailored skill-gap priorities and project ideas for target_role."""
    prompt = (
        f"Compare the candidate resume below against typical entry-to-mid-level requirements for {target_role}. "
        "List concrete missing skills, learning order, and realistic portfolio project ideas.\n\n"
        f"Detected Skills: {', '.join(resume.technical_skills)}\n"
        f"Resume Text:\n\"\"\"\n{_resume_context_snippet(resume, 4000)}\n\"\"\""
    )
    return _invoke_structured_gemini(prompt, AISkillGapPayload, config)


def match_job_with_ai(
    resume: ExtractedResume,
    job: JobListing,
    config: AppConfig,
) -> AICallResult[AIJobMatchPayload]:
    """Evaluate candidate alignment with a specific real job listing."""
    prompt = (
        "Compare the candidate's actual resume qualifications with this job posting. "
        "Do not fabricate experience.\n\n"
        f"Job Title: {job.title} at {job.company}\n"
        f"Job Description:\n{job.description[:2500]}\n\n"
        f"Candidate Skills: {', '.join(resume.technical_skills)}\n"
        f"Candidate Resume:\n{_resume_context_snippet(resume, 3500)}"
    )
    return _invoke_structured_gemini(prompt, AIJobMatchPayload, config)


def generate_improvements_with_ai(
    resume: ExtractedResume,
    target_role: str,
    config: AppConfig,
) -> AICallResult[AIImprovementsPayload]:
    """Alias wrapper for generating holistic resume improvement suggestions."""
    return rewrite_resume_sections_with_ai(resume, target_role, config)


def generate_interview_questions_with_ai(
    target_role: str,
    interview_type: str,
    difficulty: str,
    count: int,
    config: AppConfig,
    resume: Optional[ExtractedResume] = None,
) -> AICallResult[AIInterviewQuestionsPayload]:
    """Generate role-specific and resume-grounded live interview questions using Gemini."""
    resume_ctx = (
        f"Candidate Skills: {', '.join(resume.technical_skills[:20])}\n"
        f"Projects: {'; '.join(resume.projects[:4])}\n"
        f"Internships/Experience: {'; '.join((resume.internships + resume.work_experience)[:3])}\n"
        f"Education: {'; '.join(resume.education[:2])}"
        if resume is not None
        else "No resume uploaded; focus on realistic industry questions for the target role."
    )
    prompt = (
        f"You are conducting a live {interview_type} video interview for a {target_role} position "
        f"at {difficulty} level.\n"
        f"Generate exactly {count} realistic, progressive interview questions.\n"
        "Category choices: Introduction, Technical, Project Deep-Dive, Behavioral, Scenario / System Design.\n"
        "STRICT RULE: Only reference projects or skills actually present in the candidate context below; never invent credentials.\n\n"
        f"{resume_ctx}"
    )
    return _invoke_structured_gemini(prompt, AIInterviewQuestionsPayload, config)


def evaluate_interview_answer_with_ai(
    question_text: str,
    question_category: str,
    expected_topics: List[str],
    target_role: str,
    transcript: str,
    config: AppConfig,
    audio_bytes: Optional[bytes] = None,
    audio_mime: str = "audio/wav",
    resume: Optional[ExtractedResume] = None,
    previous_answers: Optional[List[Tuple[str, str]]] = None,
) -> AICallResult[AIAnswerEvaluationPayload]:
    """Evaluate a spoken or written interview response, supporting optional multimodal audio."""
    resume_context = (
        f"Candidate skills: {', '.join(resume.technical_skills[:15])}\n"
        f"Candidate projects: {'; '.join(resume.projects[:4])}\n"
        f"Candidate experience: {'; '.join((resume.internships + resume.work_experience)[:3])}\n"
        f"Candidate education: {'; '.join(resume.education[:2])}"
        if resume is not None
        else "No resume was provided."
    )
    history_context = "\n".join(
        f"Previous question: {question[:400]}\nPrevious answer: {answer[:1200]}"
        for question, answer in (previous_answers or [])[-4:]
        if question.strip() or answer.strip()
    ) or "No previous interview answers."
    prompt_text = (
        f"You are an expert technical interviewer evaluating a live video interview answer for {target_role}.\n"
        f"Resume-grounded candidate context:\n{resume_context}\n\n"
        f"Previous interview exchanges:\n{history_context}\n\n"
        f"Question ({question_category}): {question_text}\n"
        f"Expected Key Topics: {', '.join(expected_topics) or 'Clarity, problem solving, relevant examples'}\n"
        f"Captured Speech Transcript: {transcript.strip() or '(Evaluate directly from attached audio if provided)'}\n\n"
        "Score technical_score, communication_score, and structure_score strictly on a 0.0 to 10.0 scale.\n"
        "Provide concise strengths, actionable improvements, missing_concepts, a practical coaching_tip, "
        "a realistic sample_strong_answer, and one sharp follow_up_question based on the current answer, "
        "the candidate's resume, and previous interview exchanges. Do not invent candidate experience.\n"
        "If audio is attached and transcript is empty/short, populate transcribed_answer accurately from the audio.\n"
        "Never fabricate candidate experience in sample_strong_answer; frame it as an illustrative structure."
    )
    contents: Any = prompt_text
    if audio_bytes:
        contents = [
            prompt_text,
            types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime),
        ]
    return _invoke_structured_gemini(contents, AIAnswerEvaluationPayload, config)
