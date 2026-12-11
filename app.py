"""AI Resume Intelligence & Career Navigator — Main Streamlit Application."""

from __future__ import annotations

import html
from datetime import datetime, timezone
from typing import Dict, List, Optional

import streamlit as st

from src.analyzer import (
    analyze_ats_and_keywords,
    analyze_skill_gap,
    build_improvement_studio,
    extract_skills_intelligence,
    recommend_careers,
    summarize_skills_by_category,
)
from src.config import MAX_FILE_SIZE_BYTES, AppConfig, load_config, mask_secret
from src.database import VALID_JOB_STATUSES, DatabaseManager
from src.extractor import ResumeExtractionError, extract_resume, validate_uploaded_file
from src.gemini_client import analyze_resume_with_ai, match_job_with_ai
from src.job_finder import (
    build_external_search_links,
    clear_job_cache,
    filter_and_sort_jobs,
    search_live_jobs,
)
from src.knowledge_base import CAREER_ROLES, SKILL_CATEGORIES
from src.models import ExtractedResume, JobListing
from src.pdf_report import generate_one_page_pdf_report
from src.scoring import SCORING_DOCUMENTATION, score_resume
from src.ui_components import (
    inject_custom_css,
    render_career_match_chart,
    render_category_score_chart,
    render_circular_score_gauge,
    render_empty_state,
    render_hero,
    render_kpi_card,
    render_pills,
    render_proficiency_donut,
    render_skeleton_cards,
    render_skills_category_chart,
)

NAV_SECTIONS = [
    "Home",
    "Resume Analyzer",
    "Skills Intelligence",
    "ATS & Keyword Analysis",
    "Career Recommendations",
    "Skill Gap Analysis",
    "Job Finder",
    "Saved Jobs",
    "PDF Reports",
    "Settings",
]


def _init_session_state() -> None:
    defaults = {
        "nav_page": "Home",
        "uploader_key": 0,
        "uploaded_file_name": None,
        "uploaded_file_bytes": None,
        "resume_data": None,
        "skills_data": None,
        "score_report": None,
        "ats_report": None,
        "career_matches": None,
        "skill_gap_report": None,
        "improvement_studio": None,
        "ai_call_result": None,
        "target_role": "Software Developer",
        "job_search_response": None,
        "jobs_visible_limit": 10,
        "pdf_bytes": None,
        "pdf_filename": None,
        "session_gemini_key": "",
        "session_adzuna_id": "",
        "session_adzuna_key": "",
        "session_jobicy_enabled": None,
        "use_gemini_ai": True,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _get_runtime_config() -> AppConfig:
    return load_config(
        gemini_override=st.session_state.get("session_gemini_key") or None,
        adzuna_id_override=st.session_state.get("session_adzuna_id") or None,
        adzuna_key_override=st.session_state.get("session_adzuna_key") or None,
        jobicy_override=st.session_state.get("session_jobicy_enabled"),
    )


def _run_full_analysis(
    resume: ExtractedResume,
    target_role: str,
    config: AppConfig,
    db: DatabaseManager,
    run_ai: bool = True,
) -> None:
    """Run deterministic extraction/scoring/analysis + optional Gemini enrichment."""
    skills = extract_skills_intelligence(resume)
    ats = analyze_ats_and_keywords(resume, target_role, skills)
    score = score_resume(resume, target_role, skills, ats)
    careers = recommend_careers(resume, skills)
    gap = analyze_skill_gap(resume, target_role, skills)

    ai_res = None
    if run_ai and config.is_gemini_configured:
        ai_res = analyze_resume_with_ai(resume, target_role, config)

    ai_payload = ai_res.data if (ai_res and ai_res.success) else None
    studio = build_improvement_studio(resume, target_role, skills, ai_payload)

    st.session_state.resume_data = resume
    st.session_state.skills_data = skills
    st.session_state.ats_report = ats
    st.session_state.score_report = score
    st.session_state.career_matches = careers
    st.session_state.skill_gap_report = gap
    st.session_state.improvement_studio = studio
    st.session_state.ai_call_result = ai_res
    st.session_state.pdf_bytes = None  # invalidate stale PDF

    engine_mode = (
        ai_res.engine_label if (ai_res and ai_res.success) else "Rule-Based Engine"
    )
    db.save_analysis_history(
        candidate_name=resume.candidate_name,
        file_name=resume.metadata.file_name,
        target_role=target_role,
        overall_score=score.overall_score,
        ats_score=ats.ats_score,
        keyword_coverage=ats.keyword_coverage,
        engine_mode=engine_mode,
        summary_data={
            "skills_count": len(skills),
            "top_role": careers[0].role_name if careers else target_role,
            "top_match": careers[0].match_percentage if careers else 0.0,
        },
    )


def _recompute_for_target_role(new_role: str) -> None:
    """Recompute role-dependent ATS, score, skill gap, and studio without re-parsing file."""
    resume: Optional[ExtractedResume] = st.session_state.get("resume_data")
    if resume is None:
        return
    skills = st.session_state.get("skills_data") or extract_skills_intelligence(resume)
    ats = analyze_ats_and_keywords(resume, new_role, skills)
    score = score_resume(resume, new_role, skills, ats)
    gap = analyze_skill_gap(resume, new_role, skills)
    ai_res = st.session_state.get("ai_call_result")
    ai_payload = ai_res.data if (ai_res and ai_res.success) else None
    studio = build_improvement_studio(resume, new_role, skills, ai_payload)

    st.session_state.target_role = new_role
    st.session_state.ats_report = ats
    st.session_state.score_report = score
    st.session_state.skill_gap_report = gap
    st.session_state.improvement_studio = studio
    st.session_state.pdf_bytes = None


def _require_resume_or_prompt() -> Optional[ExtractedResume]:
    resume = st.session_state.get("resume_data")
    if resume is None:
        render_empty_state(
            "No Resume Analyzed Yet",
            "Upload your PDF or DOCX resume in the Resume Analyzer section to unlock personalized scores, skills intelligence, ATS diagnostics, role recommendations, and job matching.",
        )
        if st.button("Go to Resume Analyzer", type="primary"):
            st.session_state.nav_page = "Resume Analyzer"
            st.rerun()
        return None
    return resume


# ----------------------------------------------------------------------
# Page Renderers
# ----------------------------------------------------------------------
def page_home(config: AppConfig, db: DatabaseManager) -> None:
    render_hero(
        "CAREER INTELLIGENCE PLATFORM",
        "AI Resume Intelligence & Career Navigator",
        "Evaluate your resume against transparent hiring benchmarks, uncover skill gaps, explore real live job opportunities, and generate a crisp one-page A4 evaluation report.",
    )

    resume: Optional[ExtractedResume] = st.session_state.get("resume_data")
    score = st.session_state.get("score_report")
    ats = st.session_state.get("ats_report")
    careers = st.session_state.get("career_matches")
    saved_jobs = db.get_saved_jobs()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Resume Score",
            f"{score.overall_score:.1f} / 10" if score else "—",
            f"Target: {st.session_state.target_role}" if score else "Upload a resume to score",
        )
    with c2:
        render_kpi_card(
            "ATS Readiness",
            f"{ats.ats_score:.0f} / 100" if ats else "—",
            f"{ats.keyword_coverage:.0f}% keyword coverage" if ats else "Structure & keyword check",
        )
    with c3:
        top_role = careers[0] if careers else None
        render_kpi_card(
            "Top Career Match",
            f"{top_role.match_percentage:.0f}%" if top_role else "—",
            top_role.role_name if top_role else "14 tech roles evaluated",
        )
    with c4:
        render_kpi_card(
            "Saved Jobs",
            str(len(saved_jobs)),
            "Tracked in local SQLite" if saved_jobs else "Save listings from Job Finder",
        )

    col_left, col_right = st.columns([1.3, 1.0])
    with col_left:
        st.markdown("### Quick Start Workflow")
        st.markdown(
            """
            <div class="saas-card">
                <p style="margin:0 0 0.6rem 0;"><strong>1. Upload & Extract:</strong> Upload a PDF or DOCX resume (up to 10 MB, with OCR fallback for scanned PDFs).</p>
                <p style="margin:0 0 0.6rem 0;"><strong>2. Transparent Scoring:</strong> Review category-by-category points out of 10 with exact justifications.</p>
                <p style="margin:0 0 0.6rem 0;"><strong>3. Career & Skill Roadmap:</strong> Compare yourself across 14 career paths and build missing skills.</p>
                <p style="margin:0 0 0.6rem 0;"><strong>4. Live Job Discovery:</strong> Match against real vacancies from public APIs and track applications locally.</p>
                <p style="margin:0;"><strong>5. One-Page A4 Report:</strong> Export a recruiter-ready PDF summary of your evaluation.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        b1, b2, b3 = st.columns(3)
        with b1:
            if st.button("Analyze Resume", type="primary", use_container_width=True):
                st.session_state.nav_page = "Resume Analyzer"
                st.rerun()
        with b2:
            if st.button("Find Live Jobs", use_container_width=True):
                st.session_state.nav_page = "Job Finder"
                st.rerun()
        with b3:
            if st.button("Export PDF Report", use_container_width=True):
                st.session_state.nav_page = "PDF Reports"
                st.rerun()

    with col_right:
        st.markdown("### System Engine Status")
        gemini_badge = (
            f'<span class="pill pill-teal">Gemini AI Ready ({mask_secret(config.gemini_api_key)})</span>'
            if config.is_gemini_configured
            else '<span class="pill pill-blue">Rule-Based Engine Active (No API Key Needed)</span>'
        )
        adzuna_badge = (
            '<span class="pill pill-teal">Adzuna Regional API Configured</span>'
            if config.is_adzuna_configured
            else '<span class="pill pill-slate">Adzuna Optional (Public APIs Active)</span>'
        )
        st.markdown(
            f"""
            <div class="saas-card">
                <div class="kpi-label">Active Intelligence Modules</div>
                <div style="margin:0.45rem 0;">{gemini_badge}</div>
                <div style="margin:0.45rem 0;">{adzuna_badge}</div>
                <div style="margin:0.45rem 0;"><span class="pill pill-indigo">Remotive + Arbeitnow + Jobicy</span></div>
                <p class="kpi-sub" style="margin-top:0.75rem;">
                    All core analysis, scoring, career matching, and PDF reporting run reliably offline or online without fabricating candidate credentials.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    history = db.get_analysis_history(limit=5)
    if history:
        st.markdown("### Recent Analysis History")
        for row in history:
            st.markdown(
                f"""
                <div class="saas-card" style="padding:0.85rem 1.1rem;">
                    <strong>{html.escape(row['candidate_name'])}</strong> — {html.escape(row['file_name'])}
                    <span class="pill pill-blue">{row['overall_score']:.1f}/10</span>
                    <span class="pill pill-indigo">ATS {row['ats_score']:.0f}/100</span>
                    <span class="pill pill-slate">{html.escape(row['target_role'])}</span>
                    <div class="kpi-sub">{html.escape(row['engine_mode'])} • {html.escape(row['created_at'])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def page_resume_analyzer(config: AppConfig, db: DatabaseManager) -> None:
    render_hero(
        "UPLOAD & DIAGNOSTICS",
        "Resume Analyzer & Improvement Studio",
        "Upload a PDF or DOCX resume (drag-and-drop or browse), inspect parsed entities, review your transparent 10-point score, and refine phrasing without fabricated metrics.",
    )

    col_up, col_cfg = st.columns([1.6, 1.0])
    with col_cfg:
        role_options = list(CAREER_ROLES.keys())
        current_idx = role_options.index(st.session_state.target_role) if st.session_state.target_role in role_options else 2
        selected_role = st.selectbox("Target Role Benchmark", role_options, index=current_idx)
        if selected_role != st.session_state.target_role:
            st.session_state.target_role = selected_role
            if st.session_state.resume_data is not None:
                _recompute_for_target_role(selected_role)
                st.toast(f"Updated benchmarks for {selected_role}.")

        use_ai = st.toggle(
            "Enable Gemini AI Enrichment (when API key configured)",
            value=st.session_state.use_gemini_ai,
            disabled=not config.is_gemini_configured,
        )
        st.session_state.use_gemini_ai = use_ai
        if not config.is_gemini_configured:
            st.caption("Gemini key not set — deterministic rule-based engine will be used.")

    with col_up:
        uploaded = st.file_uploader(
            "Drag and drop or browse your resume (PDF or DOCX, max 10 MB)",
            type=["pdf", "docx"],
            accept_multiple_files=False,
            key=f"resume_uploader_{st.session_state.uploader_key}",
        )
        if uploaded is not None:
            raw_bytes = uploaded.getvalue()
            st.session_state.uploaded_file_name = uploaded.name
            st.session_state.uploaded_file_bytes = raw_bytes

    active_name = st.session_state.get("uploaded_file_name")
    active_bytes = st.session_state.get("uploaded_file_bytes")

    if active_name and active_bytes is not None:
        size_kb = len(active_bytes) / 1024.0
        size_label = f"{size_kb:.1f} KB" if size_kb < 1024 else f"{size_kb / 1024:.2f} MB"

        validation_ok = True
        validation_err = ""
        try:
            ext = validate_uploaded_file(active_name, active_bytes, MAX_FILE_SIZE_BYTES)
        except ResumeExtractionError as exc:
            validation_ok = False
            validation_err = str(exc)
            ext = active_name.split(".")[-1].lower()

        st.markdown(
            f"""
            <div class="saas-card">
                <strong>Selected File:</strong> {html.escape(active_name)}
                <span class="pill pill-blue">{html.escape(ext.upper())}</span>
                <span class="pill pill-slate">{html.escape(size_label)}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if not validation_ok:
            st.error(f"File validation failed: {validation_err}")

        act1, act2, act3 = st.columns([1.4, 1.0, 1.0])
        with act1:
            analyze_clicked = st.button(
                "Analyze Resume",
                type="primary",
                disabled=not validation_ok,
                use_container_width=True,
            )
        with act2:
            if st.button("Replace File", use_container_width=True):
                st.session_state.uploaded_file_name = None
                st.session_state.uploaded_file_bytes = None
                st.session_state.uploader_key += 1
                st.rerun()
        with act3:
            if st.button("Remove File & Clear", use_container_width=True):
                for key in (
                    "uploaded_file_name",
                    "uploaded_file_bytes",
                    "resume_data",
                    "skills_data",
                    "score_report",
                    "ats_report",
                    "career_matches",
                    "skill_gap_report",
                    "improvement_studio",
                    "ai_call_result",
                    "pdf_bytes",
                ):
                    st.session_state[key] = None
                st.session_state.uploader_key += 1
                st.toast("Cleared uploaded file and current analysis.")
                st.rerun()

        if analyze_clicked and validation_ok:
            skeleton_slot = st.empty()
            with skeleton_slot.container():
                render_skeleton_cards(3)
            try:
                parsed = extract_resume(active_name, active_bytes)
                _run_full_analysis(parsed, st.session_state.target_role, config, db, run_ai=use_ai)
                skeleton_slot.empty()
                st.toast("Resume extracted and evaluated successfully!")
            except ResumeExtractionError as exc:
                skeleton_slot.empty()
                st.error(f"Extraction error: {exc}")
            except Exception as exc:
                skeleton_slot.empty()
                st.error(f"Unexpected error during analysis: {exc}")

    resume: Optional[ExtractedResume] = st.session_state.get("resume_data")
    score = st.session_state.get("score_report")
    ai_res = st.session_state.get("ai_call_result")
    studio = st.session_state.get("improvement_studio")

    if resume is None or score is None:
        if not active_name:
            render_empty_state(
                "Upload Your Resume to Begin",
                "Supported formats: text-based PDF, scanned PDF (via OCR fallback), and DOCX up to 10 MB.",
            )
        return

    # Engine distinction banner
    if ai_res is not None:
        if ai_res.success:
            st.success(f"Analysis Engine: {ai_res.engine_label} + Deterministic Scoring Engine")
        else:
            st.info(f"Analysis Engine: Rule-Based Fallback Active — {ai_res.error_message}")
    else:
        st.info("Analysis Engine: Rule-Based Deterministic Engine (Gemini AI not invoked)")

    if resume.metadata.ocr_used:
        st.warning("Scanned PDF detected: text was recovered via OCR fallback. Review extracted entities below for accuracy.")

    tab_score, tab_extract, tab_studio = st.tabs(
        ["Score & Breakdown", "Extracted Resume Preview", "Resume Improvement Studio"]
    )

    with tab_score:
        left, right = st.columns([0.9, 1.7])
        with left:
            render_circular_score_gauge(score.overall_score)
            st.markdown("#### Key Strengths")
            for s in score.strengths:
                st.markdown(f"- {s}")
            st.markdown("#### Areas to Improve")
            for w in score.weaknesses:
                st.markdown(f"- {w}")

        with right:
            st.markdown("#### Category Score Breakdown (Weighted out of 10)")
            st.plotly_chart(render_category_score_chart(score), use_container_width=True)

        st.markdown("#### Transparent Category Justifications")
        for cat in score.categories:
            with st.expander(
                f"{cat.name} — {cat.score_out_of_10:.1f}/10 ({cat.weight_percent}% weight → {cat.weighted_points:.2f}/{cat.max_points:.2f} pts)"
            ):
                if cat.awarded_reasons:
                    st.markdown("**Points Awarded:**")
                    for r in cat.awarded_reasons:
                        st.markdown(f"- {r}")
                if cat.deduction_reasons:
                    st.markdown("**Points Deducted / Missing:**")
                    for d in cat.deduction_reasons:
                        st.markdown(f"- {d}")

        with st.expander("View Scoring Methodology & Weights"):
            st.code(SCORING_DOCUMENTATION, language="text")

    with tab_extract:
        p1, p2 = st.columns(2)
        with p1:
            st.markdown("#### Candidate Profile")
            st.markdown(
                f"""
                <div class="saas-card">
                    <p><strong>Name:</strong> {html.escape(resume.candidate_name)}</p>
                    <p><strong>Email:</strong> {html.escape(resume.email or 'Not found')}</p>
                    <p><strong>Phone:</strong> {html.escape(resume.phone or 'Not found')}</p>
                    <p><strong>Location:</strong> {html.escape(resume.location or 'Not found')}</p>
                    <p><strong>LinkedIn:</strong> {html.escape(resume.linkedin or 'Not found')}</p>
                    <p><strong>GitHub:</strong> {html.escape(resume.github or 'Not found')}</p>
                    <p><strong>Portfolio:</strong> {html.escape(resume.portfolio or 'Not found')}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.markdown("#### Education & Certifications")
            st.write("Education:", resume.education or ["None detected"])
            st.write("Certifications:", resume.certifications or ["None detected"])
            st.write("Achievements:", resume.achievements or ["None detected"])

        with p2:
            st.markdown("#### Extracted Skills & Experience Summary")
            st.markdown("**Programming Languages:** " + render_pills(resume.programming_languages, "blue"), unsafe_allow_html=True)
            st.markdown("**Frameworks:** " + render_pills(resume.frameworks, "indigo"), unsafe_allow_html=True)
            st.markdown("**Libraries & AI/ML:** " + render_pills(resume.libraries, "teal"), unsafe_allow_html=True)
            st.markdown("**Databases:** " + render_pills(resume.databases, "amber"), unsafe_allow_html=True)
            st.markdown("**Dev Tools & Cloud:** " + render_pills(resume.development_tools, "slate"), unsafe_allow_html=True)
            st.markdown("#### Projects / Internships / Experience")
            st.write("Projects:", resume.projects or ["None detected"])
            st.write("Internships:", resume.internships or ["None detected"])
            st.write("Work Experience:", resume.work_experience or ["None detected"])

        with st.expander(f"Document Text Preview ({resume.metadata.word_count} words, {resume.metadata.page_count} page(s), method: {resume.metadata.extraction_method})"):
            st.text_area("Extracted Resume Text", resume.raw_text, height=280, disabled=True)

    with tab_studio:
        if studio is None:
            st.info("Studio suggestions will appear once analysis completes.")
        else:
            st.caption(f"Engine: {studio.engine_mode} • Strict grounding: never fabricates jobs, metrics, or achievements.")
            st.markdown("#### Suggested Resume Headlines")
            for hl in studio.headline_options:
                st.code(hl, language="text")

            if studio.summary_rewrite:
                st.markdown("#### Professional Summary (Before vs After)")
                c_b, c_a = st.columns(2)
                with c_b:
                    st.markdown("**Before**")
                    st.info(studio.summary_rewrite.original)
                with c_a:
                    st.markdown("**Suggested Improvement (Copy Ready)**")
                    st.code(studio.summary_rewrite.improved, language="text")
                    st.caption(studio.summary_rewrite.rationale)

            if studio.project_rewrites:
                st.markdown("#### Project Bullet Improvements")
                for idx, rw in enumerate(studio.project_rewrites, start=1):
                    with st.expander(f"Project #{idx}: Before & After", expanded=(idx == 1)):
                        st.markdown(f"**Before:** {rw.original}")
                        st.markdown("**Improved (Copy Ready):**")
                        st.code(rw.improved, language="text")
                        st.caption(rw.rationale)

            if studio.internship_rewrites:
                st.markdown("#### Internship Descriptions")
                for rw in studio.internship_rewrites:
                    st.markdown(f"**Before:** {rw.original}")
                    st.code(rw.improved, language="text")
                    st.caption(rw.rationale)

            if studio.achievement_rewrites:
                st.markdown("#### Achievement Statements")
                for rw in studio.achievement_rewrites:
                    st.markdown(f"**Before:** {rw.original}")
                    st.code(rw.improved, language="text")

            st.markdown("#### Recommended Technical Skills Grouping")
            formatted_skills = "\n".join(
                f"{cat}: {', '.join(items)}" for cat, items in studio.skills_organization.items()
            )
            st.code(formatted_skills or "No technical skills detected yet.", language="text")

            col_m, col_k = st.columns(2)
            with col_m:
                st.markdown("**Missing Standard Sections:**")
                st.markdown(render_pills(studio.missing_sections, "rose", "All standard sections present"), unsafe_allow_html=True)
            with col_k:
                st.markdown("**Suggested Role Keywords:**")
                st.markdown(render_pills(studio.recommended_keywords, "amber", "Strong coverage"), unsafe_allow_html=True)


def page_skills_intelligence() -> None:
    render_hero(
        "COMPETENCY MAPPING",
        "Technical Skills Intelligence",
        "Skills grouped across 9 engineering domains with strict evidence verification—distinguishing project-demonstrated competencies from self-reported mentions.",
    )
    resume = _require_resume_or_prompt()
    if resume is None:
        return

    skills = st.session_state.get("skills_data") or extract_skills_intelligence(resume)
    if not skills:
        render_empty_state(
            "No Technical Skills Detected",
            "Add a dedicated Technical Skills section and name the languages, frameworks, and tools used in your projects.",
        )
        return

    adv = sum(1 for s in skills if s.proficiency == "Advanced")
    inter = sum(1 for s in skills if s.proficiency == "Intermediate")
    demo = sum(1 for s in skills if s.status == "Demonstrated")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Total Skills Found", str(len(skills)), f"Across {len({s.category for s in skills})} categories")
    with k2:
        render_kpi_card("Demonstrated", str(demo), "Backed by projects/experience")
    with k3:
        render_kpi_card("Intermediate+", str(adv + inter), f"{adv} Advanced, {inter} Intermediate")
    with k4:
        render_kpi_card("Self-Reported Only", str(len(skills) - demo), "Mentioned without project proof")

    ch1, ch2 = st.columns([1.3, 1.0])
    with ch1:
        st.markdown("#### Skills by Engineering Domain")
        st.plotly_chart(render_skills_category_chart(skills), use_container_width=True)
    with ch2:
        st.markdown("#### Evidence-Based Proficiency Distribution")
        st.plotly_chart(render_proficiency_donut(skills), use_container_width=True)

    f1, f2 = st.columns(2)
    with f1:
        cat_filter = st.selectbox("Filter by Category", ["All Categories"] + SKILL_CATEGORIES)
    with f2:
        prof_filter = st.selectbox("Filter by Proficiency", ["All Levels", "Advanced", "Intermediate", "Beginner"])

    filtered = [
        s
        for s in skills
        if (cat_filter == "All Categories" or s.category == cat_filter)
        and (prof_filter == "All Levels" or s.proficiency == prof_filter)
    ]

    grouped = summarize_skills_by_category(filtered)
    for cat_name in SKILL_CATEGORIES:
        cat_items = grouped.get(cat_name, [])
        if not cat_items and cat_filter != cat_name:
            continue
        st.markdown(f"#### {cat_name} ({len(cat_items)})")
        if not cat_items:
            st.caption("No skills detected in this category.")
            continue
        for sk in cat_items:
            status_cls = "pill-teal" if sk.status == "Demonstrated" else "pill-amber"
            prof_cls = "pill-indigo" if sk.proficiency == "Advanced" else "pill-blue" if sk.proficiency == "Intermediate" else "pill-slate"
            st.markdown(
                f"""
                <div class="saas-card" style="padding:0.85rem 1.1rem;">
                    <strong>{html.escape(sk.skill_name)}</strong>
                    <span class="pill {status_cls}">{html.escape(sk.status)}</span>
                    <span class="pill {prof_cls}">{html.escape(sk.proficiency)}</span>
                    <span class="pill pill-slate">Project Proof: {'Yes' if sk.project_evidence else 'No'}</span>
                    <div class="kpi-sub"><strong>Evidence:</strong> {html.escape(sk.evidence)}</div>
                    <div class="kpi-sub"><strong>Context:</strong> {html.escape(sk.related_context)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def page_ats_analysis() -> None:
    render_hero(
        "PARSING & KEYWORD DIAGNOSTICS",
        "ATS & Keyword Intelligence",
        "Audit resume structure, readability, parsing hazards, and role-specific keyword coverage against any target role.",
    )
    resume = _require_resume_or_prompt()
    if resume is None:
        return

    role_options = list(CAREER_ROLES.keys())
    idx = role_options.index(st.session_state.target_role) if st.session_state.target_role in role_options else 0
    selected = st.selectbox("Compare Resume Against Target Role", role_options, index=idx)
    if selected != st.session_state.target_role:
        _recompute_for_target_role(selected)

    ats = st.session_state.get("ats_report") or analyze_ats_and_keywords(resume, selected)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("ATS Score", f"{ats.ats_score:.0f} / 100", f"Target: {ats.target_role}")
    with k2:
        render_kpi_card("Keyword Coverage", f"{ats.keyword_coverage:.1f}%", f"{len(ats.detected_keywords)} keywords matched")
    with k3:
        render_kpi_card("Readability", ats.readability_label, f"{resume.metadata.word_count} words")
    with k4:
        render_kpi_card("Missing Sections", str(len(ats.missing_sections)), "Standard ATS headings")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Detected Role Keywords")
        st.markdown(render_pills(ats.detected_keywords, "teal", "None detected"), unsafe_allow_html=True)
        st.markdown("#### Core Role Requirements Found")
        st.markdown(render_pills(ats.role_required_found, "blue", "None matched"), unsafe_allow_html=True)
    with c2:
        st.markdown("#### Missing Role Keywords")
        st.markdown(render_pills(ats.missing_keywords, "amber", "Great coverage!"), unsafe_allow_html=True)
        st.markdown("#### Core Role Requirements Missing")
        st.markdown(render_pills(ats.role_required_missing, "rose", "All core requirements covered"), unsafe_allow_html=True)

    st.markdown("#### Structural & Parsing Checks")
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("**Detected Standard Sections:** " + render_pills(ats.detected_sections, "indigo"), unsafe_allow_html=True)
        st.markdown("**Formatting Issues:**")
        if ats.formatting_issues:
            for item in ats.formatting_issues:
                st.warning(item)
        else:
            st.success("No major formatting issues detected.")
    with col_b:
        st.markdown("**Parsing Warnings:**")
        if ats.parsing_warnings:
            for warn in ats.parsing_warnings:
                st.warning(warn)
        else:
            st.success("Clean digital text layout with low parsing risk.")
        st.markdown("**Actionable ATS Suggestions:**")
        for sug in ats.suggestions:
            st.markdown(f"- {sug}")

    st.caption(ats.disclaimer)


def page_career_recommendations() -> None:
    render_hero(
        "ROLE FIT ENGINE",
        "Career Recommendations",
        "Transparent suitability scoring across 14 engineering, data, QA, cloud, and security roles based on your verified skills, projects, and experience.",
    )
    resume = _require_resume_or_prompt()
    if resume is None:
        return

    matches = st.session_state.get("career_matches") or recommend_careers(resume)
    st.plotly_chart(render_career_match_chart(matches), use_container_width=True)

    readiness_filter = st.selectbox(
        "Filter by Readiness Classification",
        ["All", "Job Ready", "Nearly Ready", "Needs Skill Development", "Beginner / Learning Stage"],
    )

    for m in matches:
        if readiness_filter != "All" and m.readiness_status != readiness_filter:
            continue
        badge_cls = (
            "pill-teal"
            if m.readiness_status == "Job Ready"
            else "pill-blue"
            if m.readiness_status == "Nearly Ready"
            else "pill-amber"
            if m.readiness_status == "Needs Skill Development"
            else "pill-rose"
        )
        with st.container():
            st.markdown(
                f"""
                <div class="saas-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                        <h4 style="margin:0; color:#0F172A;">{html.escape(m.role_name)}</h4>
                        <div>
                            <span class="pill pill-indigo">{m.match_percentage:.1f}% Match</span>
                            <span class="pill {badge_cls}">{html.escape(m.readiness_status)}</span>
                        </div>
                    </div>
                    <p style="margin:0.5rem 0; color:#334155;">{html.escape(m.why_it_matches)}</p>
                    <div><strong>Matching Skills:</strong> {render_pills(m.matching_skills, 'teal', 'None yet')}</div>
                    <div style="margin-top:0.3rem;"><strong>Skills to Learn:</strong> {render_pills(m.skills_to_learn, 'amber', 'Core covered')}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if m.relevant_projects:
                with st.expander(f"Relevant Projects / Experience for {m.role_name}"):
                    for rp in m.relevant_projects:
                        st.markdown(f"- {rp}")


def page_skill_gap_analysis() -> None:
    render_hero(
        "LEARNING ROADMAP",
        "Skill Gap Analysis",
        "Compare your current skill set against role expectations and follow a prioritized four-stage learning roadmap.",
    )
    resume = _require_resume_or_prompt()
    if resume is None:
        return

    role_options = list(CAREER_ROLES.keys())
    idx = role_options.index(st.session_state.target_role) if st.session_state.target_role in role_options else 0
    selected = st.selectbox("Select Target Role for Gap Analysis", role_options, index=idx)
    if selected != st.session_state.target_role:
        _recompute_for_target_role(selected)

    gap = st.session_state.get("skill_gap_report") or analyze_skill_gap(resume, selected)

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Role Readiness", gap.readiness_status, f"{gap.match_percentage:.1f}% match")
    with c2:
        render_kpi_card("Existing Matching Skills", str(len(gap.existing_skills)), selected)
    with c3:
        render_kpi_card("Identified Skill Gaps", str(len(gap.missing_skills)), "Prioritized by impact")

    st.markdown("#### Existing Skills Aligned with Role")
    st.markdown(render_pills(gap.existing_skills, "teal", "None matched yet"), unsafe_allow_html=True)

    st.markdown("#### Prioritized Missing Skills")
    if not gap.missing_skills:
        st.success("All core and preferred skills for this role were detected in your resume!")
    else:
        for item in gap.missing_skills:
            prio_cls = "pill-rose" if item.priority == "High" else "pill-amber" if item.priority == "Medium" else "pill-slate"
            st.markdown(
                f"""
                <div class="saas-card" style="padding:0.9rem 1.1rem;">
                    <strong>#{item.suggested_order} — {html.escape(item.skill_name)}</strong>
                    <span class="pill {prio_cls}">{html.escape(item.priority)} Priority</span>
                    <span class="pill pill-blue">{html.escape(item.difficulty)}</span>
                    <div class="kpi-sub"><strong>Why it matters:</strong> {html.escape(item.reason)}</div>
                    <div class="kpi-sub"><strong>Practical Project:</strong> {html.escape(item.practical_project_idea)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("#### Personalized 4-Stage Learning Roadmap")
    r1, r2 = st.columns(2)
    with r1:
        st.markdown("**1. Immediate Priorities**")
        for x in gap.roadmap.immediate_priorities:
            st.markdown(f"- {x}")
        st.markdown("**3. Intermediate Development Goals**")
        for x in gap.roadmap.intermediate_goals:
            st.markdown(f"- {x}")
    with r2:
        st.markdown("**2. Short-Term Learning Goals**")
        for x in gap.roadmap.short_term_goals:
            st.markdown(f"- {x}")
        st.markdown("**4. Portfolio-Building Projects**")
        for x in gap.roadmap.portfolio_projects:
            st.markdown(f"- {x}")


def page_job_finder(config: AppConfig, db: DatabaseManager) -> None:
    render_hero(
        "LIVE VACANCY DISCOVERY",
        "Real Job Finder",
        "Search active vacancies from permitted public & configured APIs (Remotive, Arbeitnow, Jobicy, and Adzuna), scored transparently against your uploaded resume.",
    )

    resume: Optional[ExtractedResume] = st.session_state.get("resume_data")
    if resume is None:
        st.info("Tip: Upload a resume in Resume Analyzer first to unlock personalized match percentages and missing-skill insights on every job card.")

    s1, s2, s3 = st.columns([2.0, 0.9, 0.8])
    with s1:
        default_q = st.session_state.get("target_role", "Software Developer")
        search_query = st.text_input("Search Role or Keywords", value=default_q)
    with s2:
        country = st.selectbox("Adzuna Country", ["in", "us", "gb", "ca", "au", "de", "sg"], index=0)
    with s3:
        st.write("")
        st.write("")
        search_btn = st.button("Search Live Jobs", type="primary", use_container_width=True)

    if search_btn:
        clear_job_cache()
        st.session_state.jobs_visible_limit = 10
        skeleton = st.empty()
        with skeleton.container():
            render_skeleton_cards(3)
        resp = search_live_jobs(search_query, config, resume=resume, country=country, use_cache=False)
        skeleton.empty()
        st.session_state.job_search_response = resp
        if resp.any_reachable:
            st.toast(f"Retrieved {len(resp.jobs)} live job listing(s).")
        else:
            st.toast("Live job APIs could not be reached right now.", icon="⚠️")

    resp = st.session_state.get("job_search_response")
    if resp is None:
        render_empty_state(
            "Ready to Search Live Vacancies",
            "Click 'Search Live Jobs' above to query live job APIs. No sample or fabricated listings are ever displayed.",
        )
        return

    # Display API source diagnostics transparently
    with st.expander("Job API Source Status & Caching", expanded=not resp.any_reachable):
        if resp.from_cache:
            st.caption("Showing cached API results (10-minute TTL). Click 'Search Live Jobs' to force refresh.")
        for src in resp.sources:
            st.markdown(f"- **{src.source}** (`{src.status}`): {src.message}")

    if not resp.any_reachable or len(resp.jobs) == 0:
        if not resp.any_reachable:
            st.error(
                "Live job APIs are currently unreachable (offline or rate-limited). We do not fabricate job listings. Use the verified external search links below:"
            )
        else:
            st.warning("No matching live vacancies returned by the connected APIs for this query. Try broader keywords or use the external job boards below:")
        ext_links = build_external_search_links(search_query)
        cols = st.columns(len(ext_links))
        for col, (name, url) in zip(cols, ext_links.items()):
            with col:
                st.link_button(name, url, use_container_width=True)
        if not resp.jobs:
            return

    # Filters
    with st.expander("Filter & Sort Listings", expanded=True):
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            job_types = st.multiselect("Job Type", ["Full-time", "Internship", "Part-time", "Contract", "Unspecified"])
        with f2:
            work_modes = st.multiselect("Work Mode", ["Remote", "Hybrid", "On-site", "Unspecified"])
        with f3:
            exp_filter = st.selectbox("Experience Level", ["All", "Internship", "Entry", "Mid-Level", "Senior"])
        with f4:
            sort_by = st.selectbox("Sort By", ["Best match", "Newest listings"])

        f5, f6, f7 = st.columns([1.2, 1.2, 1.0])
        with f5:
            loc_filter = st.text_input("Location Filter", placeholder="e.g., India, Bangalore, Remote")
        with f6:
            role_filter = st.text_input("Keyword / Title Filter", placeholder="e.g., Python, React, Backend")
        with f7:
            salary_only = st.checkbox("Salary / Stipend disclosed only", value=False)
            hide_expired = st.checkbox("Hide expired listings", value=False)

    filtered = filter_and_sort_jobs(
        resp.jobs,
        job_types=job_types or None,
        work_modes=work_modes or None,
        location_query=loc_filter,
        role_query=role_filter,
        experience_filter=exp_filter,
        salary_only=salary_only,
        hide_expired=hide_expired,
        sort_by=sort_by,
    )

    st.markdown(f"**Showing {min(len(filtered), st.session_state.jobs_visible_limit)} of {len(filtered)} filtered listing(s)**")
    if not filtered:
        st.info("No listings match your current filters. Clear some filters to view results.")
        return

    for job in filtered[: st.session_state.jobs_visible_limit]:
        status_pill = (
            "pill-teal" if job.listing_status == "Active" else "pill-rose" if job.listing_status == "Expired" else "pill-slate"
        )
        match_pill = "pill-teal" if job.match_percentage >= 70 else "pill-blue" if job.match_percentage >= 45 else "pill-amber"
        st.markdown(
            f"""
            <div class="saas-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:0.4rem;">
                    <div>
                        <h4 style="margin:0; color:#0F172A;">{html.escape(job.title)}</h4>
                        <div style="color:#475569; font-weight:600; font-size:0.9rem;">{html.escape(job.company)} • {html.escape(job.location)}</div>
                    </div>
                    <div>
                        <span class="pill {match_pill}">{job.match_percentage:.0f}% Match</span>
                        <span class="pill {status_pill}">{html.escape(job.listing_status)}</span>
                        <span class="pill pill-indigo">{html.escape(job.source_platform)}</span>
                    </div>
                </div>
                <div style="margin:0.45rem 0;">
                    <span class="pill pill-slate">{html.escape(job.work_mode)}</span>
                    <span class="pill pill-slate">{html.escape(job.job_type)}</span>
                    <span class="pill pill-slate">Salary: {html.escape(job.salary)}</span>
                    <span class="pill pill-slate">Level: {html.escape(job.experience_level)}</span>
                    {f'<span class="pill pill-slate">Posted: {html.escape(job.posted_date)}</span>' if job.posted_date else ''}
                </div>
                <p style="font-size:0.86rem; color:#334155; margin:0.4rem 0;">{html.escape(job.description[:280])}{'...' if len(job.description) > 280 else ''}</p>
                <div style="font-size:0.82rem;">
                    <strong>Matching Skills:</strong> {render_pills(job.matching_skills[:8], 'teal', 'Evaluate resume')}
                    &nbsp;|&nbsp;
                    <strong>Missing Skills:</strong> {render_pills(job.missing_skills[:6], 'amber', 'None flagged')}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        b_apply, b_save, b_ai = st.columns([1.0, 1.0, 1.4])
        with b_apply:
            if job.apply_url and job.listing_status != "Expired":
                st.link_button("Apply Now ↗", job.apply_url, use_container_width=True)
            elif job.listing_status == "Expired":
                st.caption("Listing marked expired")
            else:
                st.caption("Direct application URL unavailable")
        with b_save:
            already = db.is_job_saved(job.job_uid)
            if already:
                st.button("Saved ✓", key=f"saved_{job.job_uid}", disabled=True, use_container_width=True)
            else:
                if st.button("Save Job", key=f"save_{job.job_uid}", use_container_width=True):
                    db.save_job(job)
                    st.toast(f"Saved '{job.title}' at {job.company}.")
                    st.rerun()
        with b_ai:
            if resume is not None and config.is_gemini_configured:
                if st.button("AI Fit Note", key=f"aifit_{job.job_uid}", use_container_width=True):
                    res = match_job_with_ai(resume, job, config)
                    if res.success and res.data:
                        st.info(res.data.fit_summary)
                    else:
                        st.caption(res.error_message or "AI fit check unavailable.")

    if len(filtered) > st.session_state.jobs_visible_limit:
        if st.button("Load 10 More Listings", use_container_width=True):
            st.session_state.jobs_visible_limit += 10
            st.rerun()


def page_saved_jobs(db: DatabaseManager) -> None:
    render_hero(
        "APPLICATION TRACKER",
        "Saved Jobs",
        "Manage bookmarked vacancies, track application stages locally in SQLite, and open verified application links.",
    )

    status_filter = st.selectbox("Filter by Application Status", ["All"] + list(VALID_JOB_STATUSES))
    saved = db.get_saved_jobs(None if status_filter == "All" else status_filter)

    if not saved:
        render_empty_state(
            "No Saved Jobs Found",
            "Bookmark jobs from the Job Finder page to track statuses (Interested, Applied, Interview, Rejected, Offer).",
        )
        return

    for rec in saved:
        st.markdown(
            f"""
            <div class="saas-card">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                    <div>
                        <h4 style="margin:0;">{html.escape(rec.title)}</h4>
                        <div style="color:#475569; font-weight:600;">{html.escape(rec.company)} • {html.escape(rec.location)}</div>
                    </div>
                    <div>
                        <span class="pill pill-indigo">{rec.match_percentage:.0f}% Match</span>
                        <span class="pill pill-blue">{html.escape(rec.status)}</span>
                        <span class="pill pill-slate">{html.escape(rec.source_platform)}</span>
                    </div>
                </div>
                <div class="kpi-sub">Saved: {html.escape(rec.saved_at)} • Updated: {html.escape(rec.updated_at)} • Salary: {html.escape(rec.salary)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns([1.2, 1.8, 0.9, 0.9])
        with c1:
            new_status = st.selectbox(
                "Status",
                list(VALID_JOB_STATUSES),
                index=list(VALID_JOB_STATUSES).index(rec.status),
                key=f"status_{rec.job_uid}",
            )
        with c2:
            new_notes = st.text_input("Notes", value=rec.notes, key=f"notes_{rec.job_uid}")
        with c3:
            st.write("")
            st.write("")
            if st.button("Update", key=f"upd_{rec.job_uid}", use_container_width=True):
                db.update_saved_job_status(rec.job_uid, new_status, new_notes)
                st.toast("Application status updated.")
                st.rerun()
        with c4:
            st.write("")
            st.write("")
            if st.button("Remove", key=f"del_{rec.job_uid}", use_container_width=True):
                db.delete_saved_job(rec.job_uid)
                st.toast("Removed saved job.")
                st.rerun()

        if rec.apply_url and rec.listing_status != "Expired":
            st.link_button("Open Original Listing ↗", rec.apply_url)
        else:
            st.caption("Direct application URL unavailable or listing expired.")


def page_pdf_reports(db: DatabaseManager) -> None:
    render_hero(
        "EXECUTIVE ONE-PAGE REPORT",
        "PDF Reports",
        "Generate and download a professionally designed, strictly one-page A4 portrait evaluation report containing scores, skills, role readiness, and recommendations.",
    )
    resume = _require_resume_or_prompt()
    if resume is None:
        return

    role_options = list(CAREER_ROLES.keys())
    idx = role_options.index(st.session_state.target_role) if st.session_state.target_role in role_options else 0
    selected_role = st.selectbox("Target Role Included in Report", role_options, index=idx)
    if selected_role != st.session_state.target_role:
        _recompute_for_target_role(selected_role)

    skills = st.session_state.get("skills_data") or extract_skills_intelligence(resume)
    ats = st.session_state.get("ats_report") or analyze_ats_and_keywords(resume, selected_role, skills)
    score = st.session_state.get("score_report") or score_resume(resume, selected_role, skills, ats)
    careers = st.session_state.get("career_matches") or recommend_careers(resume, skills)
    gap = st.session_state.get("skill_gap_report") or analyze_skill_gap(resume, selected_role, skills)

    if st.button("Generate 1-Page A4 PDF Report", type="primary"):
        safe_name = "_".join(resume.candidate_name.split()) or "Candidate"
        date_tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        filename = f"{safe_name}_Resume_Evaluation_{date_tag}.pdf"
        pdf_bytes = generate_one_page_pdf_report(
            resume=resume,
            score_report=score,
            skills=skills,
            ats_report=ats,
            career_matches=careers,
            skill_gap=gap,
            target_role=selected_role,
            analysis_date=date_tag,
        )
        st.session_state.pdf_bytes = pdf_bytes
        st.session_state.pdf_filename = filename
        db.log_report_metadata(resume.candidate_name, selected_role, score.overall_score, filename)
        st.toast("One-page A4 PDF report generated and verified!")

    if st.session_state.get("pdf_bytes"):
        size_kb = len(st.session_state.pdf_bytes) / 1024.0
        st.success(f"Report Ready: {st.session_state.pdf_filename} ({size_kb:.1f} KB) — Validated: Exactly 1 A4 Portrait Page")
        st.download_button(
            label="Download PDF Report",
            data=st.session_state.pdf_bytes,
            file_name=st.session_state.pdf_filename,
            mime="application/pdf",
            type="primary",
        )

    rep_history = db.get_report_history()
    if rep_history:
        st.markdown("### Generated Report Log")
        for r in rep_history:
            st.markdown(
                f"- **{r['file_name']}** — {r['candidate_name']} ({r['target_role']}, {r['overall_score']:.1f}/10) • {r['generated_at']}"
            )


def page_settings(config: AppConfig, db: DatabaseManager) -> None:
    render_hero(
        "CONFIGURATION & PRIVACY",
        "Settings",
        "Manage session-only API credentials, opt-in profile saving, and complete deletion of locally stored history.",
    )

    st.markdown("### API Credentials (Session-Only Overrides)")
    st.caption(
        "Keys entered here live only in memory for this browser session and are never logged or written to disk. For persistent setup, configure .env."
    )

    with st.form("api_settings_form"):
        c1, c2 = st.columns(2)
        with c1:
            st.text(f".env GEMINI_API_KEY: {mask_secret(load_config().gemini_api_key)}")
            gem_input = st.text_input("Session GEMINI_API_KEY Override", value=st.session_state.session_gemini_key, type="password")
            jobicy_val = (
                st.session_state.session_jobicy_enabled
                if st.session_state.session_jobicy_enabled is not None
                else config.jobicy_api_enabled
            )
            jobicy_toggle = st.checkbox("Enable Jobicy Public Job API", value=jobicy_val)
        with c2:
            st.text(f".env ADZUNA_APP_ID: {mask_secret(load_config().adzuna_app_id)}")
            adz_id = st.text_input("Session ADZUNA_APP_ID Override", value=st.session_state.session_adzuna_id)
            adz_key = st.text_input("Session ADZUNA_APP_KEY Override", value=st.session_state.session_adzuna_key, type="password")

        if st.form_submit_button("Apply Session Settings", type="primary"):
            st.session_state.session_gemini_key = gem_input.strip()
            st.session_state.session_adzuna_id = adz_id.strip()
            st.session_state.session_adzuna_key = adz_key.strip()
            st.session_state.session_jobicy_enabled = jobicy_toggle
            st.toast("Session settings updated.")
            st.rerun()

    st.markdown("### Privacy & Local Data Control")
    resume: Optional[ExtractedResume] = st.session_state.get("resume_data")
    if resume is not None:
        if st.button("Save Current Candidate Profile (Opt-In)"):
            db.save_candidate_profile(
                candidate_name=resume.candidate_name,
                email=resume.email,
                location=resume.location,
                target_role=st.session_state.target_role,
                skills=resume.technical_skills,
            )
            st.toast("Candidate profile saved locally.")

    profiles = db.get_saved_profiles()
    if profiles:
        st.markdown("**Opt-In Saved Profiles:**")
        for p in profiles:
            st.markdown(f"- {p['candidate_name']} ({p['target_role']}) — {len(p['skills'])} skills • {p['updated_at']}")

    st.markdown("#### Danger Zone: Delete Stored Data")
    confirm_del = st.checkbox("I confirm I want to permanently delete all saved jobs, analysis history, profiles, and report logs.")
    if st.button("Delete All Saved Candidate Data & History", disabled=not confirm_del):
        db.clear_all_data()
        st.toast("All local SQLite records deleted.")
        st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="AI Resume Intelligence & Career Navigator",
        page_icon="🎯",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css()
    _init_session_state()

    config = _get_runtime_config()
    db = DatabaseManager(config.db_path)

    with st.sidebar:
        st.markdown("## Career Navigator")
        st.caption("AI Resume Intelligence")
        st.markdown("---")
        selected_nav = st.radio(
            "Navigation",
            NAV_SECTIONS,
            index=NAV_SECTIONS.index(st.session_state.nav_page),
            label_visibility="collapsed",
        )
        if selected_nav != st.session_state.nav_page:
            st.session_state.nav_page = selected_nav
            st.rerun()

        st.markdown("---")
        resume_loaded = st.session_state.get("resume_data")
        if resume_loaded is not None:
            score = st.session_state.get("score_report")
            st.markdown(f"**Active:** {resume_loaded.candidate_name}")
            if score:
                st.caption(f"Score: {score.overall_score:.1f}/10 • {st.session_state.target_role}")
        else:
            st.caption("No resume loaded")

    page = st.session_state.nav_page
    if page == "Home":
        page_home(config, db)
    elif page == "Resume Analyzer":
        page_resume_analyzer(config, db)
    elif page == "Skills Intelligence":
        page_skills_intelligence()
    elif page == "ATS & Keyword Analysis":
        page_ats_analysis()
    elif page == "Career Recommendations":
        page_career_recommendations()
    elif page == "Skill Gap Analysis":
        page_skill_gap_analysis()
    elif page == "Job Finder":
        page_job_finder(config, db)
    elif page == "Saved Jobs":
        page_saved_jobs(db)
    elif page == "PDF Reports":
        page_pdf_reports(db)
    elif page == "Settings":
        page_settings(config, db)


if __name__ == "__main__":
    main()
