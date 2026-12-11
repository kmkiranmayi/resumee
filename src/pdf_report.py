"""One-page A4 portrait PDF evaluation report generator using ReportLab."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from src.models import (
    ATSAnalysisReport,
    CareerMatch,
    ExtractedResume,
    ScoreReport,
    SkillEvidence,
    SkillGapReport,
)

PAGE_W, PAGE_H = A4  # 595.27 x 841.89 pt

NAVY = colors.HexColor("#0F172A")
NAVY_MID = colors.HexColor("#1E293B")
ACCENT_BLUE = colors.HexColor("#2563EB")
ACCENT_INDIGO = colors.HexColor("#4F46E5")
TEAL = colors.HexColor("#0D9488")
AMBER = colors.HexColor("#D97706")
ROSE = colors.HexColor("#DC2626")
SLATE_DARK = colors.HexColor("#1E293B")
SLATE_MUTED = colors.HexColor("#475569")
BORDER = colors.HexColor("#CBD5E1")
CARD_BG = colors.HexColor("#F8FAFC")
WHITE = colors.white


def _wrap_text(
    text: str,
    max_width: float,
    font_name: str,
    font_size: float,
    max_lines: int = 3,
) -> List[str]:
    """Word-wrap text cleanly to fit within max_width and max_lines."""
    clean = " ".join((text or "").split())
    if not clean:
        return []

    words = clean.split(" ")
    lines: List[str] = []
    current = ""

    for word in words:
        candidate = f"{current} {word}".strip() if current else word
        if pdfmetrics.stringWidth(candidate, font_name, font_size) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            else:
                # Truncate single overlong token
                tok = word
                while tok and pdfmetrics.stringWidth(tok + "...", font_name, font_size) > max_width:
                    tok = tok[:-1]
                lines.append(tok + "...")
                current = ""
                continue
            current = word
            if len(lines) >= max_lines:
                break

    if current and len(lines) < max_lines:
        lines.append(current)
    elif current and len(lines) == max_lines:
        last = lines[-1]
        while last and pdfmetrics.stringWidth(last + "...", font_name, font_size) > max_width:
            last = last[:-1].rstrip()
        lines[-1] = last + "..."

    return lines[:max_lines]


def _draw_card(
    c: canvas.Canvas,
    x: float,
    y: float,
    w: float,
    h: float,
    title: Optional[str] = None,
    fill: colors.Color = CARD_BG,
) -> float:
    """Draw a rounded card with subtle border and optional header; return top content y."""
    c.saveState()
    c.setFillColor(fill)
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.7)
    c.roundRect(x, y, w, h, 7, stroke=1, fill=1)
    c.restoreState()

    if title:
        c.saveState()
        c.setFont("Helvetica-Bold", 9.5)
        c.setFillColor(NAVY)
        c.drawString(x + 10, y + h - 16, title)
        c.setStrokeColor(colors.HexColor("#E2E8F0"))
        c.setLineWidth(0.6)
        c.line(x + 10, y + h - 21, x + w - 10, y + h - 21)
        c.restoreState()
        return y + h - 33
    return y + h - 12


def _draw_bullet_list(
    c: canvas.Canvas,
    items: List[str],
    x: float,
    start_y: float,
    max_width: float,
    min_y: float,
    font_size: float = 8.2,
    line_height: float = 10.5,
    max_lines_per_item: int = 2,
    bullet_color: colors.Color = ACCENT_BLUE,
) -> float:
    """Draw wrapped bullet items bounded by min_y to prevent overflow."""
    y = start_y
    for item in items:
        lines = _wrap_text(item, max_width - 10, "Helvetica", font_size, max_lines=max_lines_per_item)
        if not lines:
            continue
        needed = len(lines) * line_height + 3
        if y - needed < min_y:
            break

        c.saveState()
        c.setFillColor(bullet_color)
        c.circle(x + 3, y + 2.5, 1.8, stroke=0, fill=1)
        c.setFont("Helvetica", font_size)
        c.setFillColor(SLATE_DARK)
        for line in lines:
            c.drawString(x + 10, y, line)
            y -= line_height
        c.restoreState()
        y -= 3
    return y


def _score_color(score_10: float) -> colors.Color:
    if score_10 >= 7.5:
        return TEAL
    if score_10 >= 5.5:
        return ACCENT_BLUE
    if score_10 >= 4.0:
        return AMBER
    return ROSE


def _draw_circular_gauge(
    c: canvas.Canvas,
    cx: float,
    cy: float,
    radius: float,
    score_10: float,
) -> None:
    """Render a crisp circular progress arc on the PDF canvas."""
    c.saveState()
    c.setLineWidth(7.5)
    c.setStrokeColor(colors.HexColor("#E2E8F0"))
    c.circle(cx, cy, radius, stroke=1, fill=0)

    pct = max(0.0, min(1.0, score_10 / 10.0))
    if pct > 0:
        c.setStrokeColor(_score_color(score_10))
        extent = -360.0 * pct
        c.arc(cx - radius, cy - radius, cx + radius, cy + radius, startAng=90, extent=extent)

    c.setFont("Helvetica-Bold", 16)
    c.setFillColor(NAVY)
    c.drawCentredString(cx, cy - 2, f"{score_10:.1f}")
    c.setFont("Helvetica", 8)
    c.setFillColor(SLATE_MUTED)
    c.drawCentredString(cx, cy - 13, "out of 10")
    c.restoreState()


def generate_one_page_pdf_report(
    resume: ExtractedResume,
    score_report: ScoreReport,
    skills: List[SkillEvidence],
    ats_report: ATSAnalysisReport,
    career_matches: List[CareerMatch],
    skill_gap: SkillGapReport,
    target_role: str,
    analysis_date: Optional[str] = None,
) -> bytes:
    """Generate and validate a strict one-page A4 portrait evaluation PDF."""
    date_str = analysis_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Resume Evaluation Report - {resume.candidate_name}")
    c.setAuthor("AI Resume Intelligence & Career Navigator")

    margin = 26.0
    content_w = PAGE_W - 2 * margin  # ~543.27

    # 1. Header Banner (y: 754 -> 816)
    header_y = 754.0
    header_h = 62.0
    c.saveState()
    c.setFillColor(NAVY)
    c.roundRect(margin, header_y, content_w, header_h, 8, stroke=0, fill=1)

    c.setFont("Helvetica-Bold", 13.5)
    c.setFillColor(WHITE)
    c.drawString(margin + 14, header_y + 42, "AI Resume Intelligence & Career Navigator")

    c.setFont("Helvetica", 9.0)
    c.setFillColor(colors.HexColor("#CBD5E1"))
    sub = f"Candidate: {resume.candidate_name}   |   Target Role: {target_role}"
    sub_wrapped = _wrap_text(sub, content_w - 150, "Helvetica", 9.0, max_lines=1)
    c.drawString(margin + 14, header_y + 25, sub_wrapped[0] if sub_wrapped else sub)

    contact_bits = [x for x in [resume.email, resume.phone, resume.location] if x]
    contact_line = " • ".join(contact_bits[:3]) if contact_bits else "Contact details not parsed"
    contact_wrapped = _wrap_text(contact_line, content_w - 150, "Helvetica", 8.0, max_lines=1)
    c.setFont("Helvetica", 8.0)
    c.setFillColor(colors.HexColor("#94A3B8"))
    c.drawString(margin + 14, header_y + 11, contact_wrapped[0] if contact_wrapped else contact_line)

    # Right header metadata badge
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(colors.HexColor("#93C5FD"))
    c.drawRightString(margin + content_w - 14, header_y + 41, f"Analysis Date: {date_str}")
    c.setFont("Helvetica", 7.8)
    c.setFillColor(colors.HexColor("#CBD5E1"))
    engine_short = score_report.engine_mode[:34]
    c.drawRightString(margin + content_w - 14, header_y + 26, engine_short)
    c.drawRightString(margin + content_w - 14, header_y + 12, f"Skills Parsed: {len(skills)}")
    c.restoreState()

    # 2. Top KPI & Score Row (y: 632 -> 744, h=112)
    row1_y = 632.0
    row1_h = 112.0

    # 2a. Overall Score Gauge Card
    c1_w = 132.0
    _draw_card(c, margin, row1_y, c1_w, row1_h, "Overall Score")
    _draw_circular_gauge(c, margin + c1_w / 2, row1_y + 52, 26, score_report.overall_score)

    top_role_match = career_matches[0] if career_matches else None
    readiness = skill_gap.readiness_status or (top_role_match.readiness_status if top_role_match else "N/A")
    c.saveState()
    c.setFont("Helvetica-Bold", 8.0)
    c.setFillColor(ACCENT_INDIGO)
    c.drawCentredString(margin + c1_w / 2, row1_y + 10, f"Readiness: {readiness[:22]}")
    c.restoreState()

    # 2b. Category Breakdown Bars Card
    c2_x = margin + c1_w + 8
    c2_w = 210.0
    cy_start = _draw_card(c, c2_x, row1_y, c2_w, row1_h, "Weighted Score Breakdown")
    bar_y = cy_start + 2
    for cat in score_report.categories:
        label = cat.name[:22]
        c.saveState()
        c.setFont("Helvetica", 7.4)
        c.setFillColor(SLATE_DARK)
        c.drawString(c2_x + 9, bar_y, label)

        bar_x = c2_x + 106
        bar_w = 68.0
        c.setFillColor(colors.HexColor("#E2E8F0"))
        c.roundRect(bar_x, bar_y - 1, bar_w, 6.0, 2, stroke=0, fill=1)
        fill_w = bar_w * max(0.0, min(1.0, cat.score_out_of_10 / 10.0))
        if fill_w > 0:
            c.setFillColor(_score_color(cat.score_out_of_10))
            c.roundRect(bar_x, bar_y - 1, fill_w, 6.0, 2, stroke=0, fill=1)

        c.setFont("Helvetica-Bold", 7.2)
        c.setFillColor(NAVY)
        c.drawRightString(c2_x + c2_w - 8, bar_y, f"{cat.score_out_of_10:.1f}/10")
        c.restoreState()
        bar_y -= 11.2

    # 2c. ATS, Keyword Coverage & Proficiency Overview Card
    c3_x = c2_x + c2_w + 8
    c3_w = content_w - c1_w - c2_w - 16
    c3_top = _draw_card(c, c3_x, row1_y, c3_w, row1_h, "ATS & Proficiency Overview")
    c.saveState()
    c.setFont("Helvetica-Bold", 8.4)
    c.setFillColor(NAVY)
    c.drawString(c3_x + 10, c3_top, f"ATS Compatibility: {ats_report.ats_score:.0f}/100")
    c.drawString(c3_x + 10, c3_top - 13, f"Keyword Coverage: {ats_report.keyword_coverage:.0f}%")

    # Proficiency counts stacked bar
    adv = sum(1 for s in skills if s.proficiency == "Advanced")
    inter = sum(1 for s in skills if s.proficiency == "Intermediate")
    beg = sum(1 for s in skills if s.proficiency == "Beginner")
    tot_s = max(1, adv + inter + beg)

    c.setFont("Helvetica-Bold", 8.0)
    c.setFillColor(SLATE_MUTED)
    c.drawString(c3_x + 10, c3_top - 30, "Skill Proficiency Distribution:")

    sb_x = c3_x + 10
    sb_y = c3_top - 42
    sb_w = c3_w - 20
    w_adv = sb_w * (adv / tot_s)
    w_int = sb_w * (inter / tot_s)
    w_beg = sb_w - w_adv - w_int

    if w_adv > 0:
        c.setFillColor(TEAL)
        c.rect(sb_x, sb_y, w_adv, 8, stroke=0, fill=1)
    if w_int > 0:
        c.setFillColor(ACCENT_BLUE)
        c.rect(sb_x + w_adv, sb_y, w_int, 8, stroke=0, fill=1)
    if w_beg > 0:
        c.setFillColor(colors.HexColor("#94A3B8"))
        c.rect(sb_x + w_adv + w_int, sb_y, w_beg, 8, stroke=0, fill=1)

    c.setFont("Helvetica", 7.6)
    c.setFillColor(SLATE_DARK)
    c.drawString(c3_x + 10, sb_y - 13, f"Adv: {adv}   |   Int: {inter}   |   Beg: {beg}")
    c.setFont("Helvetica", 7.4)
    c.setFillColor(SLATE_MUTED)
    c.drawString(c3_x + 10, sb_y - 25, f"Readability: {ats_report.readability_label}")
    c.restoreState()

    # 3. Middle Row (y: 432 -> 622, h=190)
    row2_y = 432.0
    row2_h = 190.0
    col_w = (content_w - 10) / 2.0

    # 3a. Technical Skills Summary & Important Keywords
    left_top = _draw_card(c, margin, row2_y, col_w, row2_h, "Technical Skills & Important Keywords")
    cat_summary: Dict[str, List[str]] = {}
    for sk in skills:
        cat_summary.setdefault(sk.category, []).append(sk.skill_name)

    y_cur = left_top
    if cat_summary:
        for cat_name, sk_names in list(cat_summary.items())[:5]:
            line_txt = f"{cat_name}: {', '.join(sk_names[:6])}"
            wrapped = _wrap_text(line_txt, col_w - 20, "Helvetica", 8.0, max_lines=2)
            for idx_l, wl in enumerate(wrapped):
                if y_cur < row2_y + 62:
                    break
                c.saveState()
                c.setFont("Helvetica-Bold" if idx_l == 0 else "Helvetica", 7.9)
                c.setFillColor(NAVY if idx_l == 0 else SLATE_DARK)
                c.drawString(margin + 10, y_cur, wl)
                c.restoreState()
                y_cur -= 10.5
            y_cur -= 2
    else:
        c.saveState()
        c.setFont("Helvetica", 8.2)
        c.setFillColor(SLATE_MUTED)
        c.drawString(margin + 10, y_cur, "No structured technical skills detected.")
        c.restoreState()

    # Important keywords section inside bottom of left card
    kw_y = row2_y + 52
    c.saveState()
    c.setStrokeColor(colors.HexColor("#E2E8F0"))
    c.line(margin + 10, kw_y + 10, margin + col_w - 10, kw_y + 10)
    c.setFont("Helvetica-Bold", 8.3)
    c.setFillColor(NAVY)
    c.drawString(margin + 10, kw_y - 2, f"Important Keywords ({target_role}):")

    det_kw = ", ".join(ats_report.detected_keywords[:8]) or "None matched"
    miss_kw = ", ".join(ats_report.missing_keywords[:7]) or "None missing"
    c.setFont("Helvetica", 7.6)
    c.setFillColor(TEAL)
    for ln in _wrap_text(f"Detected: {det_kw}", col_w - 20, "Helvetica", 7.6, 2):
        kw_y -= 10
        c.drawString(margin + 10, kw_y - 3, ln)
    c.setFillColor(AMBER)
    for ln in _wrap_text(f"Priority Missing: {miss_kw}", col_w - 20, "Helvetica", 7.6, 2):
        kw_y -= 10
        c.drawString(margin + 10, kw_y - 3, ln)
    c.restoreState()

    # 3b. Top 5 Job / Role Recommendations
    r_x = margin + col_w + 10
    right_top = _draw_card(c, r_x, row2_y, col_w, row2_h, "Top 5 Role Recommendations & Readiness")
    ry = right_top
    for idx, match in enumerate(career_matches[:5], start=1):
        c.saveState()
        c.setFont("Helvetica-Bold", 8.4)
        c.setFillColor(NAVY)
        c.drawString(r_x + 10, ry, f"{idx}. {match.role_name}")

        c.setFont("Helvetica-Bold", 8.2)
        c.setFillColor(ACCENT_BLUE)
        c.drawRightString(r_x + col_w - 10, ry, f"{match.match_percentage:.0f}%  ({match.readiness_status})")

        # Progress bar
        pb_y = ry - 8
        pb_w = col_w - 20
        c.setFillColor(colors.HexColor("#E2E8F0"))
        c.roundRect(r_x + 10, pb_y, pb_w, 4.5, 2, stroke=0, fill=1)
        c.setFillColor(TEAL if match.match_percentage >= 70 else ACCENT_BLUE if match.match_percentage >= 50 else AMBER)
        c.roundRect(r_x + 10, pb_y, pb_w * min(1.0, match.match_percentage / 100.0), 4.5, 2, stroke=0, fill=1)

        c.setFont("Helvetica", 7.4)
        c.setFillColor(SLATE_MUTED)
        match_line = f"Matches: {', '.join(match.matching_skills[:4]) or 'Foundational overlap'}"
        c.drawString(r_x + 10, pb_y - 9, _wrap_text(match_line, pb_w, "Helvetica", 7.4, 1)[0])
        c.restoreState()
        ry -= 31.5

    # 4. Bottom Row (y: 88 -> 422, h=334)
    row3_y = 88.0
    row3_h = 334.0

    # 4a. Left Card: Key Strengths & Missing Skills
    l3_top = _draw_card(c, margin, row3_y, col_w, row3_h, "Key Strengths & Skill Gaps")
    c.saveState()
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(TEAL)
    c.drawString(margin + 10, l3_top, "Key Strengths")
    c.restoreState()

    after_strengths_y = _draw_bullet_list(
        c,
        score_report.strengths[:4],
        margin + 10,
        l3_top - 13,
        col_w - 20,
        min_y=row3_y + 150,
        font_size=8.0,
        line_height=10.5,
        max_lines_per_item=3,
        bullet_color=TEAL,
    )

    gap_header_y = min(after_strengths_y - 6, row3_y + 152)
    c.saveState()
    c.setStrokeColor(colors.HexColor("#E2E8F0"))
    c.line(margin + 10, gap_header_y + 10, margin + col_w - 10, gap_header_y + 10)
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(ROSE)
    c.drawString(margin + 10, gap_header_y - 2, f"Missing Skills ({target_role})")
    c.restoreState()

    gap_bullets = [
        f"{item.skill_name} [{item.priority} Priority, {item.difficulty}]: {item.reason}"
        for item in skill_gap.missing_skills[:5]
    ] or ["No critical skill gaps detected for this target role."]
    _draw_bullet_list(
        c,
        gap_bullets,
        margin + 10,
        gap_header_y - 16,
        col_w - 20,
        min_y=row3_y + 10,
        font_size=8.0,
        line_height=10.5,
        max_lines_per_item=2,
        bullet_color=ROSE,
    )

    # 4b. Right Card: Top Improvement Recommendations
    r3_top = _draw_card(c, r_x, row3_y, col_w, row3_h, "Top Improvement Recommendations")
    rec_bullets = list(score_report.recommendations[:5])
    if skill_gap.roadmap.immediate_priorities:
        rec_bullets.append(f"Next Learning Step: {skill_gap.roadmap.immediate_priorities[0]}")

    after_rec_y = _draw_bullet_list(
        c,
        rec_bullets[:6],
        r_x + 10,
        r3_top,
        col_w - 20,
        min_y=row3_y + 92,
        font_size=8.1,
        line_height=10.8,
        max_lines_per_item=3,
        bullet_color=ACCENT_BLUE,
    )

    # Portfolio project highlight at bottom of right card
    proj_y = min(after_rec_y - 6, row3_y + 82)
    c.saveState()
    c.setStrokeColor(colors.HexColor("#E2E8F0"))
    c.line(r_x + 10, proj_y + 10, r_x + col_w - 10, proj_y + 10)
    c.setFont("Helvetica-Bold", 8.3)
    c.setFillColor(ACCENT_INDIGO)
    c.drawString(r_x + 10, proj_y - 2, "Recommended Portfolio Project")
    c.restoreState()
    _draw_bullet_list(
        c,
        skill_gap.roadmap.portfolio_projects[:2],
        r_x + 10,
        proj_y - 15,
        col_w - 20,
        min_y=row3_y + 10,
        font_size=7.9,
        line_height=10.2,
        max_lines_per_item=2,
        bullet_color=ACCENT_INDIGO,
    )

    # 5. Footer Disclaimer (y: 22 -> 78, h=56)
    footer_y = 22.0
    footer_h = 56.0
    _draw_card(c, margin, footer_y, content_w, footer_h, fill=colors.HexColor("#F1F5F9"))
    c.saveState()
    c.setFont("Helvetica-Bold", 7.8)
    c.setFillColor(NAVY)
    c.drawString(margin + 10, footer_y + 41, "Disclaimer — Automated & AI-Assisted Estimate:")
    disclaimer = (
        "This report combines deterministic rule-based resume heuristics with optional AI-assisted insights. "
        "Scores, ATS checks, and role readiness classifications are advisory estimates grounded in your uploaded text "
        "and do not guarantee interview selection or employer ATS outcomes. Verify all details before submitting applications."
    )
    c.setFont("Helvetica", 7.4)
    c.setFillColor(SLATE_MUTED)
    dy = footer_y + 30
    for ln in _wrap_text(disclaimer, content_w - 20, "Helvetica", 7.4, max_lines=3):
        c.drawString(margin + 10, dy, ln)
        dy -= 9.5

    c.setFont("Helvetica", 7.0)
    c.drawRightString(margin + content_w - 10, footer_y + 7, f"Generated {date_str}  |  Page 1 of 1")
    c.restoreState()

    c.showPage()
    c.save()

    pdf_bytes = buf.getvalue()
    # Programmatic single-page validation
    reader = PdfReader(io.BytesIO(pdf_bytes))
    if len(reader.pages) != 1:
        raise ValueError(f"Expected strictly 1 PDF page, generated {len(reader.pages)} pages.")
    return pdf_bytes
