"""Shared test fixtures generating real PDF, DOCX, and structured resume objects."""

from __future__ import annotations

import io
from pathlib import Path

import docx
import pymupdf as fitz  # PyMuPDF
import pytest
from PIL import Image, ImageDraw

from src.models import ExtractedResume, ExtractionMetadata

SAMPLE_RESUME_TEXT = """Priya Sharma
Bengaluru, India | priya.sharma@example.com | +91 9876543210
https://linkedin.com/in/priyasharma | https://github.com/priyasharma

Summary
Aspiring Python Developer and Backend Engineer with hands-on project and internship experience building REST APIs and SQL databases.

Education
B.Tech in Computer Science and Engineering, Visvesvaraya Technological University (2021 - 2025) - CGPA 8.6

Technical Skills
Languages: Python, SQL, JavaScript
Backend: FastAPI, Django, REST APIs
Databases: PostgreSQL, SQLite
Tools & Cloud: Git, GitHub, Docker, Linux, PyTest

Projects
- Built a FastAPI Task & Auth Backend using Python, PostgreSQL, Docker, and PyTest with JWT authentication and 92% test coverage.
- Developed an E-Commerce Inventory API with Django, REST APIs, and SQLite deployed on Linux.

Internships
- Software Engineering Intern at FinStack Labs: Engineered automated Python ETL scripts and optimized SQL queries reducing runtime by 25%.

Certifications
- AWS Cloud Practitioner Essentials

Achievements
- Finalist in Smart India Hackathon 2024 out of 250+ teams.
"""


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Create a real text-based PDF resume in memory using PyMuPDF."""
    doc = fitz.open()
    page = doc.new_page()
    y = 48
    for line in SAMPLE_RESUME_TEXT.splitlines():
        if line.strip():
            page.insert_text((45, y), line, fontsize=9.5)
        y += 14
        if y > 790:
            page = doc.new_page()
            y = 48
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def empty_pdf_bytes() -> bytes:
    """Create a valid PDF with a blank page containing no text or images."""
    doc = fitz.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def scanned_image_pdf_bytes() -> bytes:
    """Create a PDF containing an image with rendered text (no embedded text layer)."""
    img = Image.new("RGB", (900, 320), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((30, 30), "Aarav Mehta\naarav@example.com\nSkills: Python, SQL, FastAPI, Git", fill="black")
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")

    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(40, 40, 540, 220), stream=img_buf.getvalue())
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def sample_docx_bytes() -> bytes:
    """Create a real DOCX resume in memory using python-docx."""
    d = docx.Document()
    for line in SAMPLE_RESUME_TEXT.splitlines():
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.fixture
def sample_extracted_resume() -> ExtractedResume:
    """Return a rich ExtractedResume fixture for deterministic analysis/PDF tests."""
    return ExtractedResume(
        candidate_name="Priya Sharma",
        email="priya.sharma@example.com",
        phone="+91 9876543210",
        location="Bengaluru, India",
        linkedin="https://linkedin.com/in/priyasharma",
        github="https://github.com/priyasharma",
        raw_text=SAMPLE_RESUME_TEXT,
        summary_text="Aspiring Python Developer and Backend Engineer with hands-on project and internship experience.",
        sections={
            "summary": "Aspiring Python Developer and Backend Engineer.",
            "education": "B.Tech in Computer Science and Engineering",
            "skills": "Python, SQL, FastAPI, Django, PostgreSQL, Docker, Git, PyTest",
            "projects": "Built a FastAPI Task & Auth Backend using Python, PostgreSQL, Docker, and PyTest.",
            "internships": "Software Engineering Intern at FinStack Labs: Engineered automated Python ETL scripts.",
            "certifications": "AWS Cloud Practitioner Essentials",
            "achievements": "Finalist in Smart India Hackathon 2024 out of 250+ teams.",
        },
        section_headings=["summary", "education", "skills", "projects", "internships", "certifications", "achievements"],
        education=["B.Tech in Computer Science and Engineering, Visvesvaraya Technological University (2021 - 2025) - CGPA 8.6"],
        technical_skills=["Python", "SQL", "JavaScript", "FastAPI", "Django", "REST APIs", "PostgreSQL", "SQLite", "Git", "GitHub", "Docker", "Linux", "PyTest"],
        programming_languages=["Python", "SQL", "JavaScript"],
        frameworks=["FastAPI", "Django", "REST APIs"],
        libraries=["PyTest"],
        databases=["PostgreSQL", "SQLite"],
        development_tools=["Git", "GitHub", "Docker", "Linux"],
        projects=[
            "Built a FastAPI Task & Auth Backend using Python, PostgreSQL, Docker, and PyTest with JWT authentication and 92% test coverage.",
            "Developed an E-Commerce Inventory API with Django, REST APIs, and SQLite deployed on Linux.",
        ],
        internships=[
            "Software Engineering Intern at FinStack Labs: Engineered automated Python ETL scripts and optimized SQL queries reducing runtime by 25%."
        ],
        work_experience=[],
        certifications=["AWS Cloud Practitioner Essentials"],
        achievements=["Finalist in Smart India Hackathon 2024 out of 250+ teams."],
        metadata=ExtractionMetadata(
            file_name="priya_resume.pdf",
            file_type="pdf",
            file_size_bytes=20480,
            page_count=1,
            word_count=len(SAMPLE_RESUME_TEXT.split()),
            char_count=len(SAMPLE_RESUME_TEXT),
            line_count=20,
            ocr_used=False,
            extraction_method="pymupdf",
            has_tables=False,
        ),
    )


@pytest.fixture
def tmp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_app.db"
