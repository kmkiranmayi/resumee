"""Tests for resume validation, PDF/DOCX extraction, OCR fallback, and error handling."""

from __future__ import annotations

import pytest

from src.config import MAX_FILE_SIZE_BYTES
from src.extractor import ResumeExtractionError, extract_resume, validate_uploaded_file


def test_extract_valid_pdf(sample_pdf_bytes: bytes) -> None:
    resume = extract_resume("priya_resume.pdf", sample_pdf_bytes)
    assert resume.candidate_name == "Priya Sharma"
    assert resume.email == "priya.sharma@example.com"
    assert resume.github is not None and "priyasharma" in resume.github
    assert "Python" in resume.programming_languages
    assert "FastAPI" in resume.frameworks
    assert len(resume.projects) >= 2
    assert len(resume.internships) >= 1
    assert resume.metadata.file_type == "pdf"
    assert resume.metadata.ocr_used is False


def test_extract_valid_docx(sample_docx_bytes: bytes) -> None:
    resume = extract_resume("priya_resume.docx", sample_docx_bytes)
    assert resume.candidate_name == "Priya Sharma"
    assert resume.email == "priya.sharma@example.com"
    assert "PostgreSQL" in resume.databases
    assert len(resume.education) >= 1
    assert resume.metadata.file_type == "docx"


def test_empty_pdf_raises_error(empty_pdf_bytes: bytes) -> None:
    with pytest.raises(ResumeExtractionError, match="No readable text"):
        extract_resume("blank.pdf", empty_pdf_bytes)


def test_corrupt_pdf_and_docx_raise_errors() -> None:
    with pytest.raises(ResumeExtractionError, match="%PDF"):
        extract_resume("bad.pdf", b"not a real pdf binary")

    with pytest.raises(ResumeExtractionError, match="ZIP/DOCX"):
        extract_resume("bad.docx", b"not a zip file")

    with pytest.raises(ResumeExtractionError, match="word/document.xml"):
        import io, zipfile

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("hello.txt", "world")
        extract_resume("fake.docx", buf.getvalue())


def test_unsupported_extension_rejected() -> None:
    with pytest.raises(ResumeExtractionError, match="Unsupported file format"):
        validate_uploaded_file("resume.txt", b"hello world")


def test_large_file_rejected() -> None:
    oversized = b"%PDF-1.4\n" + (b"0" * (MAX_FILE_SIZE_BYTES + 10))
    with pytest.raises(ResumeExtractionError, match="exceeds"):
        validate_uploaded_file("huge.pdf", oversized, max_size_bytes=MAX_FILE_SIZE_BYTES)


def test_scanned_pdf_triggers_ocr_or_clean_error(scanned_image_pdf_bytes: bytes) -> None:
    """Verify scanned image PDF either extracts via RapidOCR or fails cleanly without silent empty output."""
    try:
        resume = extract_resume("scanned.pdf", scanned_image_pdf_bytes)
        assert resume.metadata.ocr_used is True
        assert len(resume.raw_text.strip()) >= 20
    except ResumeExtractionError as exc:
        # Acceptable if OCR model weights aren't cached offline, as long as error is explicit
        assert "No readable text" in str(exc)
