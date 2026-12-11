"""Resume file validation, PDF/DOCX text extraction, OCR fallback, and entity parsing."""

from __future__ import annotations

import io
import os
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple

import docx
import pymupdf as fitz  # PyMuPDF
import pdfplumber

from src.config import ALLOWED_EXTENSIONS, MAX_FILE_SIZE_BYTES
from src.knowledge_base import SKILL_TAXONOMY
from src.models import ExtractedResume, ExtractionMetadata

# Section heading aliases mapped to canonical section keys
SECTION_PATTERNS: Dict[str, List[str]] = {
    "summary": [
        "summary",
        "professional summary",
        "career objective",
        "objective",
        "profile",
        "about me",
    ],
    "education": [
        "education",
        "academic background",
        "academic qualifications",
        "qualifications",
        "academics",
    ],
    "skills": [
        "skills",
        "technical skills",
        "core competencies",
        "technologies",
        "tech stack",
        "skills & tools",
    ],
    "projects": [
        "projects",
        "academic projects",
        "personal projects",
        "key projects",
        "selected projects",
    ],
    "internships": [
        "internships",
        "internship",
        "internship experience",
        "industrial training",
    ],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "career history",
    ],
    "certifications": [
        "certifications",
        "certificates",
        "licenses & certifications",
        "courses & certifications",
        "training",
    ],
    "achievements": [
        "achievements",
        "honors",
        "awards",
        "accomplishments",
        "extracurricular",
        "activities",
    ],
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)?\d{3,5}[-.\s]?\d{4,5}"
)
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?", re.I)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_.-]+/?", re.I)
URL_RE = re.compile(r"https?://[^\s<>\"')]+", re.I)
LOCATION_RE = re.compile(
    r"\b([A-Z][a-zA-Z.\s]{2,25},\s*(?:[A-Z]{2}|India|USA|UK|Canada|Germany|Singapore|Australia|Remote|[A-Z][a-zA-Z]{2,20}))\b"
)


class ResumeExtractionError(Exception):
    """Raised when a resume file fails validation or cannot yield readable text."""


def validate_uploaded_file(
    file_name: str,
    file_bytes: bytes,
    max_size_bytes: int = MAX_FILE_SIZE_BYTES,
) -> Literal["pdf", "docx"]:
    """Validate extension, size limit, and magic headers before parsing."""
    if not file_name or "." not in file_name:
        raise ResumeExtractionError("File name must include a .pdf or .docx extension.")

    ext = Path(file_name).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise ResumeExtractionError(
            f"Unsupported file format '.{ext}'. Only PDF and DOCX resumes are supported."
        )

    if not file_bytes:
        raise ResumeExtractionError("The uploaded file is empty (0 bytes).")

    if len(file_bytes) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        actual_mb = len(file_bytes) / (1024 * 1024)
        raise ResumeExtractionError(
            f"File size ({actual_mb:.2f} MB) exceeds the {max_mb:.0f} MB upload limit."
        )

    if ext == "pdf" and not file_bytes.lstrip().startswith(b"%PDF"):
        raise ResumeExtractionError(
            "Invalid or corrupt PDF file: missing %PDF header signature."
        )

    if ext == "docx":
        if not file_bytes.startswith(b"PK"):
            raise ResumeExtractionError(
                "Invalid or corrupt DOCX file: file is not a valid ZIP/DOCX container."
            )
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise ResumeExtractionError(
                        "Invalid DOCX structure: missing word/document.xml."
                    )
        except zipfile.BadZipFile as exc:
            raise ResumeExtractionError(f"Corrupt DOCX archive: {exc}") from exc

    return ext  # type: ignore[return-value]


def _ocr_pdf_pages(doc: fitz.Document, warnings: List[str]) -> str:
    """Attempt OCR on rendered PDF pages using RapidOCR or Tesseract if available."""
    ocr_chunks: List[str] = []

    rapid_engine = None
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore

        rapid_engine = RapidOCR()
    except Exception:
        rapid_engine = None

    for page_index in range(len(doc)):
        page = doc[page_index]
        pix = page.get_pixmap(dpi=200)
        img_bytes = pix.tobytes("png")

        if rapid_engine is not None:
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                    tmp.write(img_bytes)
                    tmp_path = tmp.name
                result, _ = rapid_engine(tmp_path)
                if result:
                    page_lines = [entry[1] for entry in result if len(entry) >= 2 and entry[1]]
                    if page_lines:
                        ocr_chunks.append("\n".join(page_lines))
            except Exception as exc:
                warnings.append(f"RapidOCR error on page {page_index + 1}: {exc}")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
        else:
            # Fallback to pytesseract only if tesseract binary is installed on host
            try:
                from PIL import Image
                import pytesseract

                image = Image.open(io.BytesIO(img_bytes))
                text = pytesseract.image_to_string(image)
                if text and text.strip():
                    ocr_chunks.append(text.strip())
            except Exception as exc:
                warnings.append(f"OCR unavailable for page {page_index + 1}: {exc}")

    return "\n\n".join(ocr_chunks).strip()


def _extract_pdf_text(file_bytes: bytes) -> Tuple[str, int, bool, str, bool, List[str]]:
    """Extract text from PDF using PyMuPDF, pdfplumber fallback, and OCR for scanned PDFs."""
    warnings: List[str] = []
    has_tables = False
    ocr_used = False
    method = "pymupdf"

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ResumeExtractionError(f"Unable to open PDF file (it may be corrupted): {exc}") from exc

    if doc.is_encrypted:
        doc.close()
        raise ResumeExtractionError("This PDF is password-protected. Please upload an unlocked PDF.")

    page_count = len(doc)
    if page_count == 0:
        doc.close()
        raise ResumeExtractionError("The PDF file contains zero pages.")

    text_pages: List[str] = []
    for page in doc:
        page_text = page.get_text("text") or ""
        if page_text.strip():
            text_pages.append(page_text.strip())

    combined_text = "\n\n".join(text_pages).strip()

    # Fallback to pdfplumber if PyMuPDF extracted minimal text, and also inspect tables
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            plumber_pages: List[str] = []
            for page in pdf.pages:
                tables = page.extract_tables() or []
                if tables:
                    has_tables = True
                if len(re.sub(r"\s+", "", combined_text)) < 40:
                    p_txt = page.extract_text() or ""
                    if p_txt.strip():
                        plumber_pages.append(p_txt.strip())
            if len(re.sub(r"\s+", "", combined_text)) < 40 and plumber_pages:
                combined_text = "\n\n".join(plumber_pages).strip()
                method = "pdfplumber"
    except Exception as exc:
        warnings.append(f"Secondary PDF inspection warning: {exc}")

    # Detect scanned/image-only PDF and run OCR fallback
    non_ws_len = len(re.sub(r"\s+", "", combined_text))
    if non_ws_len < 40:
        warnings.append(
            "Little or no embedded text detected in PDF; attempting OCR fallback for scanned document."
        )
        ocr_text = _ocr_pdf_pages(doc, warnings)
        if len(re.sub(r"\s+", "", ocr_text)) >= 25:
            combined_text = ocr_text
            ocr_used = True
            method = "ocr_fallback"
        else:
            doc.close()
            raise ResumeExtractionError(
                "No readable text found in this PDF (even after OCR check). "
                "Please upload a text-based PDF or DOCX resume."
            )

    doc.close()
    return combined_text, page_count, ocr_used, method, has_tables, warnings


def _extract_docx_text(file_bytes: bytes) -> Tuple[str, int, bool, List[str]]:
    """Extract paragraphs, tables, and headers/footers from a DOCX file."""
    warnings: List[str] = []
    try:
        document = docx.Document(io.BytesIO(file_bytes))
    except Exception as exc:
        raise ResumeExtractionError(f"Unable to parse DOCX file: {exc}") from exc

    lines: List[str] = []
    has_tables = len(document.tables) > 0

    # Headers (some candidates put name/contact in header)
    for section in document.sections:
        for para in section.header.paragraphs:
            txt = para.text.strip()
            if txt and txt not in lines:
                lines.append(txt)

    for para in document.paragraphs:
        txt = para.text.strip()
        if txt:
            lines.append(txt)

    for table in document.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                # Deduplicate merged cell repetitions while preserving order
                unique_cells = list(dict.fromkeys(row_cells))
                lines.append(" | ".join(unique_cells))

    combined = "\n".join(lines).strip()
    if len(re.sub(r"\s+", "", combined)) < 20:
        raise ResumeExtractionError(
            "The DOCX file appears empty or contains no readable resume text."
        )

    approx_pages = max(1, (len(combined.split()) + 449) // 450)
    return combined, approx_pages, has_tables, warnings


def _normalize_heading(line: str) -> Optional[str]:
    cleaned = re.sub(r"[:\-–—|_#*]+", " ", line.strip()).strip().lower()
    if not cleaned or len(cleaned) > 45:
        return None
    for canonical, aliases in SECTION_PATTERNS.items():
        if cleaned in aliases:
            return canonical
    return None


def _split_sections(raw_text: str) -> Tuple[Dict[str, str], List[str]]:
    """Segment raw resume text into recognized canonical sections."""
    sections: Dict[str, List[str]] = {}
    found_headings: List[str] = []
    current_section = "header"
    sections[current_section] = []

    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        heading = _normalize_heading(stripped)
        if heading:
            current_section = heading
            if heading not in found_headings:
                found_headings.append(heading)
            sections.setdefault(current_section, [])
        else:
            sections.setdefault(current_section, []).append(stripped)

    return {k: "\n".join(v).strip() for k, v in sections.items() if v}, found_headings


def _extract_candidate_name(raw_text: str, email: Optional[str]) -> str:
    """Heuristically extract candidate name from top header lines."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    skip_words = {
        "resume",
        "curriculum vitae",
        "cv",
        "profile",
        "summary",
        "contact",
        "email",
        "phone",
        "mobile",
    }
    for line in lines[:8]:
        lower = line.lower()
        if any(w == lower or lower.startswith(w + ":") for w in skip_words):
            continue
        if "@" in line or "http" in lower or "linkedin" in lower or "github" in lower:
            continue
        if sum(ch.isdigit() for ch in line) > 2:
            continue
        # Strip trailing separators if name + title are on same line (e.g. "Jane Doe | Software Engineer")
        candidate = re.split(r"[|•\-–]", line)[0].strip()
        words = candidate.split()
        if 1 <= len(words) <= 4 and all(re.match(r"^[A-Za-z.'-]+$", w) for w in words):
            return candidate

    if email:
        local = email.split("@")[0]
        parts = [p.capitalize() for p in re.split(r"[._-]+", local) if p.isalpha()]
        if parts:
            return " ".join(parts[:3])
    return "Candidate"


def _extract_list_items(section_text: str) -> List[str]:
    """Split a section into meaningful bullet/entry items."""
    if not section_text:
        return []
    items: List[str] = []
    for line in section_text.splitlines():
        clean = re.sub(r"^[•\-\*\u2022\u25cf\d.)\s]+", "", line).strip()
        if len(clean) >= 4:
            items.append(clean)
    return items


def _match_skill_token(text_lower: str, alias: str) -> bool:
    """Word-boundary aware matching for technical skill aliases."""
    escaped = re.escape(alias.lower())
    pattern = rf"(?<![A-Za-z0-9+#.]){escaped}(?![A-Za-z0-9+#.])"
    return re.search(pattern, text_lower) is not None


def _extract_skills_by_taxonomy(raw_text: str) -> Dict[str, List[str]]:
    """Extract canonical skills grouped into resume extractor fields."""
    text_lower = raw_text.lower()
    languages: List[str] = []
    frameworks: List[str] = []
    libraries: List[str] = []
    databases: List[str] = []
    dev_tools: List[str] = []
    all_tech: List[str] = []

    for skill_name, (category, aliases) in SKILL_TAXONOMY.items():
        if any(_match_skill_token(text_lower, alias) for alias in aliases):
            all_tech.append(skill_name)
            if category == "Programming languages":
                languages.append(skill_name)
            elif category in {"Frontend development", "Backend development"}:
                frameworks.append(skill_name)
            elif category in {"Frameworks and libraries", "AI and machine learning"}:
                libraries.append(skill_name)
            elif category == "Databases":
                databases.append(skill_name)
            elif category in {"Developer tools", "Cloud and DevOps"}:
                dev_tools.append(skill_name)

    return {
        "all_tech": all_tech,
        "languages": languages,
        "frameworks": frameworks,
        "libraries": libraries,
        "databases": databases,
        "dev_tools": dev_tools,
    }


def extract_resume(file_name: str, file_bytes: bytes) -> ExtractedResume:
    """Validate, extract text (with OCR fallback if needed), and parse resume entities."""
    ext = validate_uploaded_file(file_name, file_bytes)

    if ext == "pdf":
        raw_text, page_count, ocr_used, method, has_tables, warnings = _extract_pdf_text(file_bytes)
    else:
        raw_text, page_count, has_tables, warnings = _extract_docx_text(file_bytes)
        ocr_used = False
        method = "python-docx"

    sections, found_headings = _split_sections(raw_text)

    email_match = EMAIL_RE.search(raw_text)
    email = email_match.group(0) if email_match else None

    phone = None
    for p_match in PHONE_RE.finditer(raw_text):
        digits = re.sub(r"\D", "", p_match.group(0))
        if 10 <= len(digits) <= 15:
            phone = p_match.group(0).strip()
            break

    linkedin_match = LINKEDIN_RE.search(raw_text)
    linkedin = linkedin_match.group(0) if linkedin_match else None

    github_match = GITHUB_RE.search(raw_text)
    github = github_match.group(0) if github_match else None

    portfolio = None
    for url_match in URL_RE.finditer(raw_text):
        url = url_match.group(0).rstrip(".,;)")
        if "linkedin.com" not in url.lower() and "github.com" not in url.lower():
            portfolio = url
            break

    location = None
    header_scope = "\n".join(raw_text.splitlines()[:10])
    loc_match = LOCATION_RE.search(header_scope)
    if loc_match:
        location = loc_match.group(1).strip()

    candidate_name = _extract_candidate_name(raw_text, email)
    skills_map = _extract_skills_by_taxonomy(raw_text)

    education = _extract_list_items(sections.get("education", ""))
    projects = _extract_list_items(sections.get("projects", ""))
    internships = _extract_list_items(sections.get("internships", ""))
    work_experience = _extract_list_items(sections.get("experience", ""))
    certifications = _extract_list_items(sections.get("certifications", ""))
    achievements = _extract_list_items(sections.get("achievements", ""))

    # Detect internships mentioned inside experience section
    if not internships and work_experience:
        internships = [item for item in work_experience if "intern" in item.lower()]

    words = raw_text.split()
    metadata = ExtractionMetadata(
        file_name=file_name,
        file_type=ext,
        file_size_bytes=len(file_bytes),
        page_count=page_count,
        word_count=len(words),
        char_count=len(raw_text),
        line_count=len([ln for ln in raw_text.splitlines() if ln.strip()]),
        ocr_used=ocr_used,
        extraction_method=method,
        has_tables=has_tables,
        warnings=warnings,
    )

    return ExtractedResume(
        candidate_name=candidate_name,
        email=email,
        phone=phone,
        location=location,
        linkedin=linkedin,
        github=github,
        portfolio=portfolio,
        raw_text=raw_text,
        summary_text=sections.get("summary", ""),
        sections=sections,
        section_headings=found_headings,
        education=education,
        technical_skills=skills_map["all_tech"],
        programming_languages=skills_map["languages"],
        frameworks=skills_map["frameworks"],
        libraries=skills_map["libraries"],
        databases=skills_map["databases"],
        development_tools=skills_map["dev_tools"],
        projects=projects,
        internships=internships,
        work_experience=work_experience,
        certifications=certifications,
        achievements=achievements,
        metadata=metadata,
    )
