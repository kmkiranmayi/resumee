"""End-to-end Streamlit UI smoke tests across all 10 navigation pages (empty and analyzed states)."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.analyzer import (
    analyze_ats_and_keywords,
    analyze_skill_gap,
    build_improvement_studio,
    extract_skills_intelligence,
    recommend_careers,
)
from src.scoring import score_resume

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_boots_and_navigates_all_10_sections_empty_state(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "ui_test.db"))
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception

    expected_sections = [
        "Home",
        "Resume Analyzer",
        "Skills Intelligence",
        "ATS & Keyword Analysis",
        "Career Recommendations",
        "Skill Gap Analysis",
        "AI Video Interview",
        "Job Finder",
        "Saved Jobs",
        "PDF Reports",
        "Settings",
    ]
    nav_radio = at.sidebar.radio[0]
    assert list(nav_radio.options) == expected_sections

    for section in expected_sections:
        nav_radio.set_value(section).run()
        assert not at.exception, f"Exception raised on empty-state page: {section}"


def test_app_full_analyzed_workflow_across_all_pages(
    monkeypatch, tmp_path: Path, sample_extracted_resume
) -> None:
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "ui_test_full.db"))
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()

    skills = extract_skills_intelligence(sample_extracted_resume)
    ats = analyze_ats_and_keywords(sample_extracted_resume, "Python Developer", skills)
    score = score_resume(sample_extracted_resume, "Python Developer", skills, ats)
    careers = recommend_careers(sample_extracted_resume, skills)
    gap = analyze_skill_gap(sample_extracted_resume, "Python Developer", skills)
    studio = build_improvement_studio(sample_extracted_resume, "Python Developer", skills)

    at.session_state["target_role"] = "Python Developer"
    at.session_state["resume_data"] = sample_extracted_resume
    at.session_state["skills_data"] = skills
    at.session_state["ats_report"] = ats
    at.session_state["score_report"] = score
    at.session_state["career_matches"] = careers
    at.session_state["skill_gap_report"] = gap
    at.session_state["improvement_studio"] = studio

    for section in [
        "Home",
        "Resume Analyzer",
        "Skills Intelligence",
        "ATS & Keyword Analysis",
        "Career Recommendations",
        "Skill Gap Analysis",
        "AI Video Interview",
        "Job Finder",
        "Saved Jobs",
        "PDF Reports",
        "Settings",
    ]:
        at.sidebar.radio[0].set_value(section).run()
        assert not at.exception, f"Exception raised on analyzed page: {section}"

    # Verify starting Live Video Interview works cleanly in UI
    at.sidebar.radio[0].set_value("AI Video Interview").run()
    start_btns = [b for b in at.button if "Start Live Video Interview" in b.label]
    assert len(start_btns) == 1
    start_btns[0].click().run()
    assert not at.exception
    assert at.session_state["iv_active"] is True
    assert len(at.session_state["iv_questions"]) == 5

    # Verify PDF generation button on PDF Reports page
    at.sidebar.radio[0].set_value("PDF Reports").run()
    gen_btns = [b for b in at.button if "Generate 1-Page A4 PDF Report" in b.label]
    assert len(gen_btns) == 1
    gen_btns[0].click().run()
    assert not at.exception
    assert at.session_state["pdf_bytes"] is not None
    assert at.session_state["pdf_bytes"].startswith(b"%PDF")
