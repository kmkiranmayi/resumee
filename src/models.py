"""Pydantic data models and validation schemas across the platform."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ExtractionMetadata(BaseModel):
    """Metadata describing how a resume file was parsed."""

    file_name: str
    file_type: Literal["pdf", "docx"]
    file_size_bytes: int
    page_count: int = 1
    word_count: int = 0
    char_count: int = 0
    line_count: int = 0
    ocr_used: bool = False
    extraction_method: str = "text"
    has_tables: bool = False
    warnings: List[str] = Field(default_factory=list)


class ExtractedResume(BaseModel):
    """Structured representation of all content parsed from a resume."""

    candidate_name: str = "Candidate"
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None

    raw_text: str = ""
    summary_text: str = ""
    sections: Dict[str, str] = Field(default_factory=dict)
    section_headings: List[str] = Field(default_factory=list)

    education: List[str] = Field(default_factory=list)
    technical_skills: List[str] = Field(default_factory=list)
    programming_languages: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    libraries: List[str] = Field(default_factory=list)
    databases: List[str] = Field(default_factory=list)
    development_tools: List[str] = Field(default_factory=list)

    projects: List[str] = Field(default_factory=list)
    internships: List[str] = Field(default_factory=list)
    work_experience: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)

    metadata: ExtractionMetadata


class SkillEvidence(BaseModel):
    """Detailed intelligence record for an identified technical skill."""

    skill_name: str
    category: str
    evidence: str
    status: Literal["Demonstrated", "Self-reported"]
    proficiency: Literal["Beginner", "Intermediate", "Advanced"]
    project_evidence: bool = False
    related_context: str = ""


class CategoryScore(BaseModel):
    """Transparent scoring breakdown for a single weighted category."""

    name: str
    weight_percent: int
    score_out_of_10: float
    weighted_points: float
    max_points: float
    awarded_reasons: List[str] = Field(default_factory=list)
    deduction_reasons: List[str] = Field(default_factory=list)


class ScoreReport(BaseModel):
    """Complete deterministic resume score report out of 10."""

    overall_score: float
    categories: List[CategoryScore]
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    engine_mode: str = "Rule-Based Scoring Engine"
    scored_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    )


class ATSAnalysisReport(BaseModel):
    """ATS compatibility and role-specific keyword analysis."""

    target_role: str
    ats_score: float
    keyword_coverage: float
    detected_keywords: List[str] = Field(default_factory=list)
    missing_keywords: List[str] = Field(default_factory=list)
    role_required_found: List[str] = Field(default_factory=list)
    role_required_missing: List[str] = Field(default_factory=list)
    detected_sections: List[str] = Field(default_factory=list)
    missing_sections: List[str] = Field(default_factory=list)
    formatting_issues: List[str] = Field(default_factory=list)
    parsing_warnings: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    readability_label: str = "Good"
    disclaimer: str = (
        "ATS compatibility scores are diagnostic estimates based on standard parsing "
        "heuristics and role keywords. Different employer ATS platforms weigh fields differently "
        "and no tool can guarantee ATS pass rates."
    )


class CareerMatch(BaseModel):
    """Role suitability assessment for a specific career track."""

    role_name: str
    match_percentage: float
    readiness_status: Literal[
        "Job Ready",
        "Nearly Ready",
        "Needs Skill Development",
        "Beginner / Learning Stage",
    ]
    why_it_matches: str
    matching_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    relevant_projects: List[str] = Field(default_factory=list)
    skills_to_learn: List[str] = Field(default_factory=list)


class SkillGapItem(BaseModel):
    """Missing skill prioritized with difficulty and learning context."""

    skill_name: str
    priority: Literal["High", "Medium", "Low"]
    difficulty: Literal["Beginner-Friendly", "Moderate", "Challenging"]
    suggested_order: int
    reason: str
    practical_project_idea: str


class LearningRoadmap(BaseModel):
    """Structured four-stage learning roadmap for a target role."""

    immediate_priorities: List[str] = Field(default_factory=list)
    short_term_goals: List[str] = Field(default_factory=list)
    intermediate_goals: List[str] = Field(default_factory=list)
    portfolio_projects: List[str] = Field(default_factory=list)


class SkillGapReport(BaseModel):
    """Comprehensive skill gap comparison for a chosen target role."""

    target_role: str
    existing_skills: List[str] = Field(default_factory=list)
    missing_skills: List[SkillGapItem] = Field(default_factory=list)
    roadmap: LearningRoadmap
    match_percentage: float = 0.0
    readiness_status: str = "Needs Skill Development"


class BeforeAfterRewrite(BaseModel):
    """Before-and-after resume text improvement grounded in original content."""

    section: str
    original: str
    improved: str
    rationale: str


class ImprovementStudioResult(BaseModel):
    """Interactive resume improvement suggestions without fabricated metrics."""

    headline_options: List[str] = Field(default_factory=list)
    summary_rewrite: Optional[BeforeAfterRewrite] = None
    project_rewrites: List[BeforeAfterRewrite] = Field(default_factory=list)
    internship_rewrites: List[BeforeAfterRewrite] = Field(default_factory=list)
    achievement_rewrites: List[BeforeAfterRewrite] = Field(default_factory=list)
    skills_organization: Dict[str, List[str]] = Field(default_factory=dict)
    missing_sections: List[str] = Field(default_factory=list)
    recommended_keywords: List[str] = Field(default_factory=list)
    engine_mode: str = "Rule-Based Engine"


class AIAnalysisResult(BaseModel):
    """Schema-validated output from Gemini AI resume analysis."""

    executive_summary: str = Field(..., min_length=10)
    candidate_strengths: List[str] = Field(default_factory=list)
    improvement_priorities: List[str] = Field(default_factory=list)
    additional_skills_detected: List[str] = Field(default_factory=list)
    recommended_roles_notes: Dict[str, str] = Field(default_factory=dict)
    suggested_headline: str = ""
    improved_summary: str = ""
    project_improvements: List[BeforeAfterRewrite] = Field(default_factory=list)
    ats_observations: List[str] = Field(default_factory=list)


class JobListing(BaseModel):
    """Normalized job listing returned from real external job APIs."""

    job_uid: str
    title: str
    company: str
    location: str = "Unspecified"
    work_mode: Literal["Remote", "Hybrid", "On-site", "Unspecified"] = "Unspecified"
    job_type: Literal["Full-time", "Part-time", "Internship", "Contract", "Unspecified"] = "Unspecified"
    salary: str = "Not disclosed"
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    experience_level: str = "Not specified"
    posted_date: str = ""
    posted_timestamp: float = 0.0
    description: str = ""
    source_platform: str
    apply_url: Optional[str] = None
    listing_status: Literal["Active", "Expired", "Unavailable"] = "Active"
    tags: List[str] = Field(default_factory=list)
    matching_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    match_percentage: float = 0.0
    match_rationale: str = ""


class SavedJobRecord(BaseModel):
    """Locally persisted job record with application tracking status."""

    id: Optional[int] = None
    job_uid: str
    title: str
    company: str
    location: str
    work_mode: str
    job_type: str
    salary: str
    experience_level: str
    posted_date: str
    match_percentage: float
    matching_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    source_platform: str
    apply_url: Optional[str] = None
    listing_status: str = "Active"
    status: Literal["Interested", "Applied", "Interview", "Rejected", "Offer"] = "Interested"
    notes: str = ""
    saved_at: str = ""
    updated_at: str = ""


class InterviewQuestion(BaseModel):
    """Single interview prompt tailored to candidate resume and target role."""

    question_id: str
    index: int
    category: Literal[
        "Introduction",
        "Technical",
        "Project Deep-Dive",
        "Behavioral",
        "Scenario / System Design",
    ]
    prompt: str
    expected_topics: List[str] = Field(default_factory=list)
    difficulty: Literal["Fresher / Intern", "Entry / Junior", "Mid-Level"] = "Entry / Junior"
    follow_up_hint: str = ""


class DeliveryTelemetry(BaseModel):
    """Objective audio/video delivery metrics from the live interview booth."""

    duration_sec: float = 0.0
    word_count: int = 0
    speaking_wpm: float = 0.0
    filler_word_count: int = 0
    filler_words_found: List[str] = Field(default_factory=list)
    camera_active: bool = False
    mic_active: bool = False
    lighting_score: float = 0.0
    presence_score: float = 0.0


class AnswerEvaluation(BaseModel):
    """Multi-dimensional AI or rule-based evaluation of a single interview response."""

    question_id: str
    question_text: str
    category: str
    transcript: str
    technical_score: float
    communication_score: float
    structure_score: float
    delivery_score: float
    overall_score: float
    strengths: List[str] = Field(default_factory=list)
    improvements: List[str] = Field(default_factory=list)
    missing_concepts: List[str] = Field(default_factory=list)
    coaching_tip: str = ""
    sample_strong_answer: str = ""
    follow_up_question: str = ""
    telemetry: DeliveryTelemetry = Field(default_factory=DeliveryTelemetry)
    engine_mode: str = "Rule-Based Interview Engine"


class InterviewSessionSummary(BaseModel):
    """Complete mock interview scorecard and readiness verdict."""

    candidate_name: str
    target_role: str
    interview_type: str
    difficulty: str
    overall_score: float
    readiness_verdict: str
    category_averages: Dict[str, float] = Field(default_factory=dict)
    evaluations: List[AnswerEvaluation] = Field(default_factory=list)
    top_strengths: List[str] = Field(default_factory=list)
    priority_improvements: List[str] = Field(default_factory=list)
    engine_mode: str = "Rule-Based Interview Engine"
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    )

