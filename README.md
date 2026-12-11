# AI Resume Intelligence & Career Navigator

A full-stack Python & Streamlit career intelligence platform that parses PDF/DOCX resumes (with OCR fallback for scanned PDFs), scores candidate profiles transparently out of 10, maps technical skills across 9 domains, audits ATS & keyword coverage, evaluates 14 career paths, builds 4-stage learning roadmaps, discovers real live job listings via permitted APIs, tracks saved applications in SQLite, and generates a strictly one-page A4 evaluation PDF.

---

## Features Implemented

1. **Premium SaaS UI (`app.py`, `src/ui_components.py`)**: 10-section navigation (Home, Resume Analyzer + Improvement Studio, Skills Intelligence, ATS & Keyword Analysis, Career Recommendations, Skill Gap Analysis, Job Finder, Saved Jobs, PDF Reports, Settings) with custom navy/indigo/slate styling, SVG circular gauge, Plotly charts, skeleton loaders, empty states, and toast notifications.
2. **Resume Upload & Extraction (`src/extractor.py`)**: Drag-and-drop PDF/DOCX up to 10 MB, magic-byte & corruption validation, `PyMuPDF` + `pdfplumber` + `python-docx` parsing, automatic `RapidOCR` / `pytesseract` OCR fallback for scanned PDFs, and structured extraction of contact links, education, projects, internships, work experience, certifications, achievements, and skills.
3. **Optional Gemini AI + Rule-Based Engine (`src/gemini_client.py`)**: Official `google-genai` SDK integration with structured JSON schemas, Pydantic validation, timeout protection, and graceful fallback for missing keys, invalid keys, quota limits, network errors, unavailable models, or malformed JSON. The interview module generates resume-grounded questions, scores submitted answers, and uses resume/history context for follow-ups. Browser speech captions are live; Gemini evaluates the completed response, with optional recorded-audio evaluation rather than a continuous Gemini Live API stream.
4. **Transparent 10-Point Scoring Engine (`src/scoring.py`)**: Deterministic weighted scoring (20% Technical Skills, 20% Projects & Practical Experience, 10% Education & Certifications, 15% ATS Compatibility, 15% Keyword Coverage, 10% Formatting & Readability, 10% Experience & Achievements) with point-by-point justifications.
5. **Skills Intelligence & Career Navigator (`src/analyzer.py`, `src/knowledge_base.py`)**: 9 technical categories with strict evidence-based proficiency (`Beginner`, `Intermediate`, `Advanced`), 14 career role evaluations with readiness classifications (`Job Ready`, `Nearly Ready`, `Needs Skill Development`, `Beginner / Learning Stage`), 4-stage skill gap roadmaps, and a grounded Resume Improvement Studio.
6. **Real Job Finder (`src/job_finder.py`)**: Aggregates live vacancies from **Remotive**, **Arbeitnow**, **Jobicy** (configurable), and **Adzuna** (when credentials are configured), with TTL caching, rate-limit handling, filters, sorting, personalized match percentages, verified `Apply Now` links, and honest external search fallback links when APIs are offline/rate-limited.
7. **SQLite Persistence & Privacy (`src/database.py`)**: Local SQLite storage (`data/app_data.db`) using parameterized SQL for saved jobs, application statuses (`Interested`, `Applied`, `Interview`, `Rejected`, `Offer`), analysis history, opt-in candidate profiles, PDF report logs, and one-click full data deletion.
8. **One-Page A4 PDF Reports (`src/pdf_report.py`)**: ReportLab-generated portrait A4 evaluation report verified via `pypdf` to be strictly 1 page with zero overflow.

---

## Windows 10 / 11 Quick Launch

1. Extract the project ZIP archive.
2. Open the extracted `resumee` folder.
3. *(Optional)* Copy `.env.example` to `.env` (auto-created on first run) and add your credentials:
   - `GEMINI_API_KEY` (optional — enables Gemini AI enrichment; rule-based engine works without it)
   - `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` (optional — enables regional Adzuna job listings such as India/US/UK)
   - `JOBICY_API_ENABLED=true`
4. Double-click **`run.bat`**.
5. Open **Google Chrome** and visit **`http://localhost:8501`**.

---

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Known Limitations & Disclaimers

- **ATS & Scoring Estimates**: Scores and ATS diagnostics reflect standard parsing and role-keyword heuristics; actual employer ATS platforms vary and no score guarantees interview selection.
- **Job API Availability**: Remotive and Jobicy focus primarily on remote roles; Arbeitnow focuses heavily on European/remote roles; regional listings (e.g., India/US/UK on-site/hybrid) require optional free `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` credentials. If offline or rate-limited, legitimate external search links are provided instead of fake jobs.
- **Scanned PDF OCR**: On-device RapidOCR handles standard scanned resumes; very low-resolution or handwritten scans may still fail text extraction.
