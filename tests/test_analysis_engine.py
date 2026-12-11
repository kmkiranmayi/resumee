"""Tests for skill intelligence, deterministic scoring, ATS, career recommendations, and skill gaps."""

from __future__ import annotations

from src.analyzer import (
    analyze_ats_and_keywords,
    analyze_skill_gap,
    build_improvement_studio,
    extract_skills_intelligence,
    recommend_careers,
)
from src.knowledge_base import CAREER_ROLES
from src.models import ExtractedResume, ExtractionMetadata
from src.scoring import score_resume


def test_skills_intelligence_no_inflated_advanced_proficiency() -> None:
    """Simple mention in Skills list must NOT be classified as Advanced."""
    minimal_text = "Rahul Verma\nSkills\nPython, Docker, Kubernetes, React\n"
    minimal = ExtractedResume(
        candidate_name="Rahul Verma",
        raw_text=minimal_text,
        sections={"skills": "Python, Docker, Kubernetes, React"},
        section_headings=["skills"],
        technical_skills=["Python", "Docker", "Kubernetes", "React"],
        metadata=ExtractionMetadata(
            file_name="min.pdf",
            file_type="pdf",
            file_size_bytes=512,
            word_count=10,
            char_count=len(minimal_text),
        ),
    )
    skills = extract_skills_intelligence(minimal)
    assert len(skills) == 4
    for sk in skills:
        assert sk.status == "Self-reported"
        assert sk.proficiency == "Beginner"
        assert sk.project_evidence is False


def test_skills_intelligence_demonstrated_vs_self_reported(sample_extracted_resume: ExtractedResume) -> None:
    skills = extract_skills_intelligence(sample_extracted_resume)
    by_name = {s.skill_name: s for s in skills}
    assert by_name["Python"].status == "Demonstrated"
    assert by_name["Python"].proficiency in {"Intermediate", "Advanced"}
    assert by_name["JavaScript"].status == "Self-reported"
    assert by_name["JavaScript"].proficiency == "Beginner"


def test_scoring_weights_and_reproducibility(sample_extracted_resume: ExtractedResume) -> None:
    report1 = score_resume(sample_extracted_resume, target_role="Python Developer")
    report2 = score_resume(sample_extracted_resume, target_role="Python Developer")

    assert report1.overall_score == report2.overall_score
    assert 0.0 <= report1.overall_score <= 10.0
    assert sum(c.weight_percent for c in report1.categories) == 100
    assert round(sum(c.max_points for c in report1.categories), 2) == 10.0
    assert len(report1.categories) == 7
    assert len(report1.strengths) >= 1


def test_ats_analysis_role_specific(sample_extracted_resume: ExtractedResume) -> None:
    py_ats = analyze_ats_and_keywords(sample_extracted_resume, target_role="Python Developer")
    fe_ats = analyze_ats_and_keywords(sample_extracted_resume, target_role="Frontend Developer")

    assert 0.0 <= py_ats.ats_score <= 100.0
    assert py_ats.keyword_coverage > fe_ats.keyword_coverage
    assert "React" in fe_ats.role_required_missing


def test_career_recommendations_covers_all_14_roles(sample_extracted_resume: ExtractedResume) -> None:
    matches = recommend_careers(sample_extracted_resume)
    assert len(matches) == len(CAREER_ROLES) == 14
    top_names = [m.role_name for m in matches[:4]]
    assert "Python Developer" in top_names or "Backend Developer" in top_names
    valid_statuses = {"Job Ready", "Nearly Ready", "Needs Skill Development", "Beginner / Learning Stage"}
    assert all(m.readiness_status in valid_statuses for m in matches)


def test_skill_gap_and_missing_info_handling() -> None:
    sparse = ExtractedResume(
        candidate_name="Alex",
        raw_text="Alex\nEducation\nBSc Computer Science",
        sections={"education": "BSc Computer Science"},
        section_headings=["education"],
        education=["BSc Computer Science"],
        metadata=ExtractionMetadata(
            file_name="sparse.docx",
            file_type="docx",
            file_size_bytes=400,
            word_count=6,
            char_count=35,
        ),
    )
    score = score_resume(sparse, target_role="Cloud Engineer")
    assert score.overall_score < 5.0
    gap = analyze_skill_gap(sparse, "Cloud Engineer")
    assert len(gap.missing_skills) >= 4
    assert len(gap.roadmap.immediate_priorities) >= 1
    assert len(gap.roadmap.portfolio_projects) >= 1

    studio = build_improvement_studio(sparse, "Cloud Engineer")
    assert len(studio.headline_options) >= 1
    assert len(studio.missing_sections) >= 1
