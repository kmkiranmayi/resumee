"""Transparent, reproducible 10-point resume scoring engine."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from src.analyzer import analyze_ats_and_keywords, extract_skills_intelligence
from src.models import (
    ATSAnalysisReport,
    CategoryScore,
    ExtractedResume,
    ScoreReport,
    SkillEvidence,
)

SCORING_DOCUMENTATION = """
Scoring Rules (Total = 10.0 Points, 100% Reproducible):
1. Technical Skills (20%, max 2.0 pts):
   - Breadth across recognized technical skills (up to 4 pts/10)
   - Ratio of demonstrated skills (evidenced in projects/experience) vs self-reported only (up to 4 pts/10)
   - Coverage across multiple engineering domains/categories (up to 2 pts/10)
2. Projects & Practical Experience (20%, max 2.0 pts):
   - Number of concrete project/internship entries (up to 4 pts/10)
   - Technical depth (technologies named, action verbs, architecture/outcomes) (up to 4 pts/10)
   - GitHub/Portfolio proof links (up to 2 pts/10)
3. Education & Certifications (10%, max 1.0 pt):
   - Education section present with degree/institution details (up to 6 pts/10)
   - Relevant certifications or coursework listed (up to 4 pts/10)
4. ATS Compatibility (15%, max 1.5 pts):
   - Normalized directly from structural ATS score (contact details, standard headings, layout/OCR safety)
5. Keyword Coverage (15%, max 1.5 pts):
   - Normalized from role-specific keyword coverage percentage against selected target role
6. Formatting & Readability (10%, max 1.0 pt):
   - Balanced word count (180-900 words), clean bullet structure, concise line length, non-OCR text
7. Experience & Achievements (10%, max 1.0 pt):
   - Work experience / internships (up to 5 pts/10)
   - Quantifiable impact or honors/achievements (up to 5 pts/10)
""".strip()


def _clamp_10(value: float) -> float:
    return round(max(0.0, min(10.0, value)), 2)


def _score_technical_skills(skills: List[SkillEvidence]) -> CategoryScore:
    awarded: List[str] = []
    deducted: List[str] = []

    if not skills:
        deducted.append("No recognized technical skills were detected in the resume.")
        return CategoryScore(
            name="Technical skills",
            weight_percent=20,
            score_out_of_10=0.0,
            weighted_points=0.0,
            max_points=2.0,
            awarded_reasons=awarded,
            deduction_reasons=deducted,
        )

    total = len(skills)
    demonstrated = [s for s in skills if s.status == "Demonstrated"]
    categories = {s.category for s in skills}

    breadth_pts = min(4.0, (total / 10.0) * 4.0)
    demo_ratio = len(demonstrated) / total
    demo_pts = demo_ratio * 4.0
    domain_pts = min(2.0, (len(categories) / 4.0) * 2.0)

    raw = _clamp_10(breadth_pts + demo_pts + domain_pts)
    awarded.append(f"Identified {total} technical skill(s) across {len(categories)} domain(s).")
    if demonstrated:
        awarded.append(f"{len(demonstrated)}/{total} skills are demonstrated inside projects or experience.")
    else:
        deducted.append("Skills are only self-reported; none are linked to project or experience bullets.")

    if total < 6:
        deducted.append("Limited skill breadth (< 6 recognized technical skills).")
    if len(categories) < 3:
        deducted.append("Narrow category spread; include tools, databases, or CS fundamentals where applicable.")

    return CategoryScore(
        name="Technical skills",
        weight_percent=20,
        score_out_of_10=raw,
        weighted_points=round(raw * 0.20, 2),
        max_points=2.0,
        awarded_reasons=awarded,
        deduction_reasons=deducted,
    )


def _score_projects_practical(resume: ExtractedResume) -> CategoryScore:
    awarded: List[str] = []
    deducted: List[str] = []

    entries = resume.projects + resume.internships
    if not entries:
        deducted.append("No projects or internships detected.")
        pts = 1.0 if resume.github or resume.portfolio else 0.0
        if pts > 0:
            awarded.append("GitHub/portfolio link provided in header.")
        else:
            deducted.append("Missing GitHub or portfolio link to verify practical work.")
        return CategoryScore(
            name="Projects and practical experience",
            weight_percent=20,
            score_out_of_10=pts,
            weighted_points=round(pts * 0.20, 2),
            max_points=2.0,
            awarded_reasons=awarded,
            deduction_reasons=deducted,
        )

    count_pts = min(4.0, (len(entries) / 3.0) * 4.0)
    detailed = [
        e
        for e in entries
        if len(e.split()) >= 7
        and any(
            v in e.lower()
            for v in ("built", "developed", "designed", "implemented", "created", "using", "with", "api", "app", "model")
        )
    ]
    depth_pts = (len(detailed) / len(entries)) * 4.0
    link_pts = 2.0 if (resume.github or resume.portfolio) else 0.0

    raw = _clamp_10(count_pts + depth_pts + link_pts)
    awarded.append(f"Detected {len(resume.projects)} project item(s) and {len(resume.internships)} internship item(s).")
    if detailed:
        awarded.append(f"{len(detailed)}/{len(entries)} entries describe concrete implementation details.")
    else:
        deducted.append("Project descriptions are brief; clarify stack, role, and functionality.")

    if link_pts == 0.0:
        deducted.append("No GitHub or portfolio URL detected.")
    else:
        awarded.append("Included verifiable GitHub/portfolio link.")

    return CategoryScore(
        name="Projects and practical experience",
        weight_percent=20,
        score_out_of_10=raw,
        weighted_points=round(raw * 0.20, 2),
        max_points=2.0,
        awarded_reasons=awarded,
        deduction_reasons=deducted,
    )


def _score_education_certs(resume: ExtractedResume) -> CategoryScore:
    awarded: List[str] = []
    deducted: List[str] = []

    edu_pts = 0.0
    if resume.education:
        edu_pts = 5.0
        edu_joined = " ".join(resume.education).lower()
        if any(k in edu_joined for k in ("b.tech", "b.e", "bachelor", "master", "m.tech", "bsc", "msc", "mca", "university", "college", "cgpa", "gpa", "%")):
            edu_pts = 6.0
        awarded.append(f"Education section parsed ({len(resume.education)} entry/entries).")
    else:
        deducted.append("Education section missing or not clearly labeled.")

    cert_pts = min(4.0, len(resume.certifications) * 2.0)
    if resume.certifications:
        awarded.append(f"Listed {len(resume.certifications)} certification(s)/training item(s).")
    else:
        deducted.append("No certifications listed (optional, but adds domain validation for freshers).")

    raw = _clamp_10(edu_pts + cert_pts)
    return CategoryScore(
        name="Education and certifications",
        weight_percent=10,
        score_out_of_10=raw,
        weighted_points=round(raw * 0.10, 2),
        max_points=1.0,
        awarded_reasons=awarded,
        deduction_reasons=deducted,
    )


def _score_ats_compatibility(ats: ATSAnalysisReport) -> CategoryScore:
    raw = _clamp_10(ats.ats_score / 10.0)
    awarded: List[str] = []
    deducted: List[str] = []

    if ats.ats_score >= 75:
        awarded.append(f"Strong structural ATS score ({ats.ats_score}/100) with {len(ats.detected_sections)} standard section(s).")
    else:
        awarded.append(f"Baseline ATS structure score is {ats.ats_score}/100.")

    for issue in ats.formatting_issues[:2] + ats.parsing_warnings[:2]:
        deducted.append(issue)

    return CategoryScore(
        name="ATS compatibility",
        weight_percent=15,
        score_out_of_10=raw,
        weighted_points=round(raw * 0.15, 2),
        max_points=1.5,
        awarded_reasons=awarded,
        deduction_reasons=deducted,
    )


def _score_keyword_coverage(ats: ATSAnalysisReport) -> CategoryScore:
    raw = _clamp_10(ats.keyword_coverage / 10.0)
    awarded = [
        f"Matched {len(ats.detected_keywords)} relevant keyword(s) for {ats.target_role} ({ats.keyword_coverage}% coverage)."
    ]
    deducted: List[str] = []
    if ats.role_required_missing:
        deducted.append(
            f"Missing core {ats.target_role} skill keywords: {', '.join(ats.role_required_missing[:4])}."
        )
    elif ats.keyword_coverage < 60:
        deducted.append("Low overall role keyword density; align phrasing with job descriptions.")

    return CategoryScore(
        name="Keyword coverage",
        weight_percent=15,
        score_out_of_10=raw,
        weighted_points=round(raw * 0.15, 2),
        max_points=1.5,
        awarded_reasons=awarded,
        deduction_reasons=deducted,
    )


def _score_formatting_readability(resume: ExtractedResume) -> CategoryScore:
    awarded: List[str] = []
    deducted: List[str] = []
    pts = 10.0

    wc = resume.metadata.word_count
    if 180 <= wc <= 900:
        awarded.append(f"Well-balanced resume length ({wc} words across {resume.metadata.page_count} page(s)).")
    elif wc < 180:
        pts -= 3.5
        deducted.append(f"Resume is sparse ({wc} words); expand technical details.")
    else:
        pts -= 2.0
        deducted.append(f"Resume is lengthy ({wc} words); tighten wording for rapid recruiter scanning.")

    if resume.metadata.page_count > 2:
        pts -= 1.5
        deducted.append(f"Spans {resume.metadata.page_count} pages; 1-2 pages is preferred.")

    if resume.metadata.ocr_used:
        pts -= 2.0
        deducted.append("Scanned PDF required OCR; export a clean digital PDF/DOCX for sharper typography.")

    bullet_count = sum(
        1 for ln in resume.raw_text.splitlines() if ln.strip().startswith(("-", "*", "•"))
    )
    if bullet_count >= 4:
        awarded.append("Consistent bulleted formatting improves readability.")
    else:
        pts -= 1.5
        deducted.append("Few bullet points detected; use bullets instead of dense paragraphs.")

    raw = _clamp_10(pts)
    return CategoryScore(
        name="Formatting and readability",
        weight_percent=10,
        score_out_of_10=raw,
        weighted_points=round(raw * 0.10, 2),
        max_points=1.0,
        awarded_reasons=awarded,
        deduction_reasons=deducted,
    )


def _score_experience_achievements(resume: ExtractedResume) -> CategoryScore:
    awarded: List[str] = []
    deducted: List[str] = []

    exp_entries = resume.work_experience + resume.internships
    exp_pts = min(5.0, len(exp_entries) * 2.5)
    if exp_entries:
        awarded.append(f"Includes {len(exp_entries)} work/internship entry/entries.")
    else:
        deducted.append("No formal work experience or internships listed.")

    quant_hits = len(re.findall(r"\b\d+(?:\.\d+)?%|\b\d+\+\b|\b\d+x\b", resume.raw_text))
    ach_pts = min(3.0, len(resume.achievements) * 1.5) + min(2.0, quant_hits * 0.7)
    if resume.achievements:
        awarded.append(f"Highlights {len(resume.achievements)} achievement/award item(s).")
    else:
        deducted.append("No dedicated achievements or awards section detected.")

    if quant_hits > 0:
        awarded.append(f"Contains {quant_hits} measurable metric(s) / quantified outcome(s).")
    else:
        deducted.append("No quantified results detected; add real metrics where available.")

    raw = _clamp_10(exp_pts + ach_pts)
    return CategoryScore(
        name="Experience and achievements",
        weight_percent=10,
        score_out_of_10=raw,
        weighted_points=round(raw * 0.10, 2),
        max_points=1.0,
        awarded_reasons=awarded,
        deduction_reasons=deducted,
    )


def score_resume(
    resume: ExtractedResume,
    target_role: str = "Software Developer",
    skills: Optional[List[SkillEvidence]] = None,
    ats_report: Optional[ATSAnalysisReport] = None,
) -> ScoreReport:
    """Compute transparent 10-point score across the 7 required weighted categories."""
    skill_list = skills if skills is not None else extract_skills_intelligence(resume)
    ats = ats_report if ats_report is not None else analyze_ats_and_keywords(resume, target_role, skill_list)

    categories = [
        _score_technical_skills(skill_list),
        _score_projects_practical(resume),
        _score_education_certs(resume),
        _score_ats_compatibility(ats),
        _score_keyword_coverage(ats),
        _score_formatting_readability(resume),
        _score_experience_achievements(resume),
    ]

    overall = round(min(10.0, sum(c.weighted_points for c in categories)), 2)

    strengths: List[str] = []
    weaknesses: List[str] = []
    recommendations: List[str] = []

    for cat in sorted(categories, key=lambda c: c.score_out_of_10, reverse=True):
        if cat.score_out_of_10 >= 6.5 and cat.awarded_reasons:
            strengths.append(f"{cat.name} ({cat.score_out_of_10}/10): {cat.awarded_reasons[0]}")
        elif cat.score_out_of_10 < 6.0 and cat.deduction_reasons:
            weaknesses.append(f"{cat.name} ({cat.score_out_of_10}/10): {cat.deduction_reasons[0]}")

    for cat in sorted(categories, key=lambda c: c.score_out_of_10):
        if cat.deduction_reasons:
            recommendations.append(f"Improve {cat.name}: {cat.deduction_reasons[0]}")
    for sug in ats.suggestions:
        if sug not in recommendations:
            recommendations.append(sug)

    if not strengths:
        strengths.append("Resume was successfully extracted and parsed into structured sections.")
    if not weaknesses:
        weaknesses.append("No major structural gaps; continue tailoring bullets to specific target postings.")

    return ScoreReport(
        overall_score=overall,
        categories=categories,
        strengths=strengths[:5],
        weaknesses=weaknesses[:5],
        recommendations=recommendations[:6],
        engine_mode="Rule-Based Deterministic Scoring Engine",
    )
