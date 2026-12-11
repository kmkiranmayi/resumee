"""Tests for one-page A4 ReportLab PDF report generation and validation."""

from __future__ import annotations

import io

from pypdf import PdfReader

from src.analyzer import (
    analyze_ats_and_keywords,
    analyze_skill_gap,
    extract_skills_intelligence,
    recommend_careers,
)
from src.models import ExtractedResume
from src.pdf_report import generate_one_page_pdf_report
from src.scoring import score_resume


def test_generate_one_page_a4_pdf(sample_extracted_resume: ExtractedResume) -> None:
    skills = extract_skills_intelligence(sample_extracted_resume)
    ats = analyze_ats_and_keywords(sample_extracted_resume, "Python Developer", skills)
    score = score_resume(sample_extracted_resume, "Python Developer", skills, ats)
    careers = recommend_careers(sample_extracted_resume, skills)
    gap = analyze_skill_gap(sample_extracted_resume, "Python Developer", skills)

    pdf_bytes = generate_one_page_pdf_report(
        resume=sample_extracted_resume,
        score_report=score,
        skills=skills,
        ats_report=ats,
        career_matches=careers,
        skill_gap=gap,
        target_role="Python Developer",
        analysis_date="2026-12-11",
    )

    assert len(pdf_bytes) > 1500
    assert pdf_bytes.startswith(b"%PDF")

    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) == 1

    page = reader.pages[0]
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)
    # A4 portrait ~ 595.27 x 841.89
    assert 590 <= width <= 600
    assert 838 <= height <= 846

    extracted_text = page.extract_text() or ""
    assert "Priya Sharma" in extracted_text
    assert "Python Developer" in extracted_text
    assert "2026-12-11" in extracted_text
    assert "Disclaimer" in extracted_text
