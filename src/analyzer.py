"""Rule-based analysis engine: Skills Intelligence, ATS & Keywords, Career Matching, Skill Gaps, and Resume Improvement Studio."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from src.knowledge_base import (
    CAREER_ROLES,
    SKILL_CATEGORIES,
    SKILL_DIFFICULTY,
    SKILL_TAXONOMY,
)
from src.models import (
    AIAnalysisResult,
    ATSAnalysisReport,
    BeforeAfterRewrite,
    CareerMatch,
    ExtractedResume,
    ImprovementStudioResult,
    LearningRoadmap,
    SkillEvidence,
    SkillGapItem,
    SkillGapReport,
)

ACTION_VERBS = [
    "built",
    "developed",
    "designed",
    "implemented",
    "engineered",
    "created",
    "automated",
    "optimized",
    "integrated",
    "deployed",
    "analyzed",
    "tested",
    "refactored",
    "architected",
    "led",
]

WEAK_OPENERS = (
    "worked on",
    "helped with",
    "did ",
    "made ",
    "responsible for",
    "involved in",
    "assisted in",
)


def _match_alias_in_text(text_lower: str, alias: str) -> bool:
    escaped = re.escape(alias.lower())
    pattern = rf"(?<![A-Za-z0-9+#.]){escaped}(?![A-Za-z0-9+#.])"
    return re.search(pattern, text_lower) is not None


def _find_evidence_lines(lines: List[str], aliases: List[str]) -> List[str]:
    matches: List[str] = []
    for line in lines:
        low = line.lower()
        if any(_match_alias_in_text(low, alias) for alias in aliases):
            matches.append(line.strip())
    return matches


def extract_skills_intelligence(resume: ExtractedResume) -> List[SkillEvidence]:
    """Identify technical skills across 9 categories with strict evidence-based proficiency."""
    raw_lines = [ln.strip() for ln in resume.raw_text.splitlines() if ln.strip()]
    practical_lines = (
        resume.projects + resume.internships + resume.work_experience + resume.achievements
    )
    results: List[SkillEvidence] = []

    for skill_name, (category, aliases) in SKILL_TAXONOMY.items():
        all_hits = _find_evidence_lines(raw_lines, aliases)
        if not all_hits:
            continue

        practical_hits = _find_evidence_lines(practical_lines, aliases)
        has_project_evidence = len(practical_hits) > 0

        if has_project_evidence:
            status = "Demonstrated"
            related_context = practical_hits[0][:140]
            evidence_snippet = practical_hits[0][:160]
        else:
            status = "Self-reported"
            related_context = "Listed in skills/summary without project or work bullet proof"
            evidence_snippet = all_hits[0][:160]

        # Strict proficiency rule: never infer Advanced from a simple mention
        depth_markers = (
            "architect",
            "production",
            "deployed",
            "optimized",
            "scalable",
            "pipeline",
            "microservices",
            "ci/cd",
            "end-to-end",
            "led",
        )
        has_depth = any(
            any(marker in hit.lower() for marker in depth_markers)
            for hit in practical_hits
        )

        if len(practical_hits) >= 2 and (has_depth or len(practical_hits) >= 3):
            proficiency = "Advanced"
        elif len(practical_hits) >= 1:
            proficiency = "Intermediate"
        else:
            proficiency = "Beginner"

        results.append(
            SkillEvidence(
                skill_name=skill_name,
                category=category,
                evidence=evidence_snippet,
                status=status,
                proficiency=proficiency,
                project_evidence=has_project_evidence,
                related_context=related_context,
            )
        )

    # Sort by category order then proficiency weight
    prof_rank = {"Advanced": 0, "Intermediate": 1, "Beginner": 2}
    cat_rank = {cat: idx for idx, cat in enumerate(SKILL_CATEGORIES)}
    results.sort(key=lambda s: (cat_rank.get(s.category, 99), prof_rank[s.proficiency], s.skill_name))
    return results


def summarize_skills_by_category(skills: List[SkillEvidence]) -> Dict[str, List[SkillEvidence]]:
    """Group SkillEvidence items into all 9 canonical categories."""
    grouped: Dict[str, List[SkillEvidence]] = {cat: [] for cat in SKILL_CATEGORIES}
    for skill in skills:
        grouped.setdefault(skill.category, []).append(skill)
    return grouped


def analyze_ats_and_keywords(
    resume: ExtractedResume,
    target_role: str = "Software Developer",
    skills: Optional[List[SkillEvidence]] = None,
) -> ATSAnalysisReport:
    """Evaluate ATS structure, readability, formatting risks, and role-specific keyword coverage."""
    role = CAREER_ROLES.get(target_role, CAREER_ROLES["Software Developer"])
    skill_list = skills if skills is not None else extract_skills_intelligence(resume)
    candidate_skills = {s.skill_name for s in skill_list}
    text_lower = resume.raw_text.lower()

    # Role required + preferred + ATS keywords
    role_req_found = [s for s in role.required_skills if s in candidate_skills]
    role_req_missing = [s for s in role.required_skills if s not in candidate_skills]

    role_keywords_pool = list(
        dict.fromkeys(
            [s.lower() for s in role.required_skills + role.preferred_skills] + role.ats_keywords
        )
    )
    detected_keywords: List[str] = []
    missing_keywords: List[str] = []

    for kw in role_keywords_pool:
        if _match_alias_in_text(text_lower, kw) or any(
            kw == s.lower() for s in candidate_skills
        ):
            detected_keywords.append(kw)
        else:
            missing_keywords.append(kw)

    keyword_coverage = (
        round((len(detected_keywords) / len(role_keywords_pool)) * 100.0, 1)
        if role_keywords_pool
        else 0.0
    )

    # Check standard ATS sections
    expected_sections = ["education", "skills", "projects", "experience"]
    detected_sections = list(resume.section_headings)
    missing_sections = [
        sec.title()
        for sec in expected_sections
        if sec not in detected_sections
        and not (sec == "experience" and "internships" in detected_sections)
    ]

    formatting_issues: List[str] = []
    parsing_warnings: List[str] = []
    suggestions: List[str] = []

    ats_points = 100.0

    # Contact completeness
    if not resume.email:
        ats_points -= 12
        formatting_issues.append("Missing email address in header.")
    if not resume.phone:
        ats_points -= 8
        formatting_issues.append("Missing phone number in header.")
    if not (resume.linkedin or resume.github):
        ats_points -= 5
        suggestions.append("Add LinkedIn and GitHub profile URLs so recruiters can verify code and work.")

    # Section headings
    if len(detected_sections) < 3:
        ats_points -= 15
        formatting_issues.append(
            "Few standard section headings detected (Education, Skills, Projects, Experience)."
        )
    if missing_sections:
        ats_points -= min(15, 5 * len(missing_sections))
        suggestions.append(
            f"Include clear standard headings for missing sections: {', '.join(missing_sections)}."
        )

    # Tables / OCR / layout warnings
    if resume.metadata.has_tables:
        ats_points -= 8
        parsing_warnings.append(
            "Tables detected in document; complex multi-column tables can scramble text order in legacy ATS parsers."
        )
    if resume.metadata.ocr_used:
        ats_points -= 12
        parsing_warnings.append(
            "Resume was extracted via OCR (scanned image PDF). Export a native text PDF or DOCX for reliable ATS parsing."
        )

    # Length & readability checks
    wc = resume.metadata.word_count
    if wc < 150:
        ats_points -= 15
        formatting_issues.append(
            f"Resume is very short ({wc} words); expand project/experience details with concrete technical scope."
        )
        readability = "Too Brief"
    elif wc > 1100:
        ats_points -= 8
        formatting_issues.append(
            f"Resume is quite dense ({wc} words); tighten bullets to keep key details scannable on 1-2 pages."
        )
        readability = "Dense"
    else:
        readability = "Good"

    # Bullet / action verb check
    bullet_lines = [
        ln
        for ln in resume.raw_text.splitlines()
        if ln.strip().startswith(("-", "*", "•"))
    ]
    if len(bullet_lines) < 3 and len(resume.projects) + len(resume.work_experience) > 0:
        ats_points -= 5
        suggestions.append("Use concise bullet points starting with strong action verbs (Built, Designed, Implemented).")

    # Blend structural ATS score with keyword readiness
    ats_score = round(max(0.0, min(100.0, ats_points * 0.75 + keyword_coverage * 0.25)), 1)

    if role_req_missing:
        suggestions.append(
            f"For {role.name}, incorporate verifiable work or projects covering: {', '.join(role_req_missing[:5])}."
        )
    if not suggestions:
        suggestions.append("Structure and keyword alignment look solid; tailor project bullets directly to each job posting.")

    return ATSAnalysisReport(
        target_role=role.name,
        ats_score=ats_score,
        keyword_coverage=keyword_coverage,
        detected_keywords=detected_keywords[:30],
        missing_keywords=missing_keywords[:20],
        role_required_found=role_req_found,
        role_required_missing=role_req_missing,
        detected_sections=[s.title() for s in detected_sections],
        missing_sections=missing_sections,
        formatting_issues=formatting_issues,
        parsing_warnings=parsing_warnings,
        suggestions=suggestions,
        readability_label=readability,
    )


def _classify_readiness(
    match_pct: float,
) -> str:
    if match_pct >= 78.0:
        return "Job Ready"
    if match_pct >= 58.0:
        return "Nearly Ready"
    if match_pct >= 35.0:
        return "Needs Skill Development"
    return "Beginner / Learning Stage"


def recommend_careers(
    resume: ExtractedResume,
    skills: Optional[List[SkillEvidence]] = None,
) -> List[CareerMatch]:
    """Score and rank all 14 supported career roles using transparent deterministic criteria."""
    skill_list = skills if skills is not None else extract_skills_intelligence(resume)
    candidate_skills = {s.skill_name for s in skill_list}
    demonstrated_skills = {s.skill_name for s in skill_list if s.status == "Demonstrated"}

    project_corpus = resume.projects + resume.internships + resume.work_experience
    edu_cert_text = " ".join(resume.education + resume.certifications).lower()
    has_experience = len(resume.internships) + len(resume.work_experience) > 0

    matches: List[CareerMatch] = []
    for role_name, role in CAREER_ROLES.items():
        req = role.required_skills
        pref = role.preferred_skills

        req_matched = [s for s in req if s in candidate_skills]
        req_missing = [s for s in req if s not in candidate_skills]
        pref_matched = [s for s in pref if s in candidate_skills]
        pref_missing = [s for s in pref if s not in candidate_skills]

        # 55% required skills (extra tiny credit if demonstrated in projects)
        req_score = 0.0
        if req:
            req_weights = [
                1.0 if s in demonstrated_skills else 0.85 if s in candidate_skills else 0.0
                for s in req
            ]
            req_score = (sum(req_weights) / len(req)) * 55.0

        # 25% preferred skills
        pref_score = (len(pref_matched) / len(pref)) * 25.0 if pref else 0.0

        # 15% relevant project/internship evidence
        relevant_projects: List[str] = []
        for entry in project_corpus:
            low = entry.lower()
            if any(_match_alias_in_text(low, kw) for kw in role.project_keywords) or any(
                s.lower() in low for s in req_matched + pref_matched
            ):
                relevant_projects.append(entry[:130])

        proj_ratio = min(1.0, len(relevant_projects) / 2.0) if project_corpus else 0.0
        proj_score = proj_ratio * 15.0

        # 5% education / certs / experience bonus
        edu_bonus = 0.0
        if any(
            k in edu_cert_text
            for k in ("computer", "software", "data", "engineering", "b.tech", "b.e", "bsc", "mca", "m.tech", "cs", "it")
        ):
            edu_bonus += 3.0
        if has_experience or resume.certifications:
            edu_bonus += 2.0

        match_pct = round(min(100.0, req_score + pref_score + proj_score + edu_bonus), 1)
        readiness = _classify_readiness(match_pct)

        matching_all = list(dict.fromkeys(req_matched + pref_matched))
        missing_all = list(dict.fromkeys(req_missing + pref_missing))

        if matching_all:
            why = (
                f"Matches {len(req_matched)}/{len(req)} required skills "
                f"({', '.join(req_matched[:4]) or 'none'}) and {len(pref_matched)}/{len(pref)} preferred skills"
            )
            if relevant_projects:
                why += f", backed by {len(relevant_projects)} relevant project/experience item(s)."
            else:
                why += "."
        else:
            why = f"Limited overlap with core {role_name} requirements so far; foundational build-up recommended."

        skills_to_learn = (req_missing + pref_missing)[:6]

        matches.append(
            CareerMatch(
                role_name=role_name,
                match_percentage=match_pct,
                readiness_status=readiness,  # type: ignore[arg-type]
                why_it_matches=why,
                matching_skills=matching_all,
                missing_skills=missing_all,
                relevant_projects=relevant_projects[:4],
                skills_to_learn=skills_to_learn,
            )
        )

    matches.sort(key=lambda m: m.match_percentage, reverse=True)
    return matches


def analyze_skill_gap(
    resume: ExtractedResume,
    target_role: str,
    skills: Optional[List[SkillEvidence]] = None,
) -> SkillGapReport:
    """Compare candidate skills against a target role and construct a 4-stage learning roadmap."""
    role = CAREER_ROLES.get(target_role, CAREER_ROLES["Software Developer"])
    skill_list = skills if skills is not None else extract_skills_intelligence(resume)
    candidate_skills = {s.skill_name for s in skill_list}

    career_matches = recommend_careers(resume, skill_list)
    role_match = next((m for m in career_matches if m.role_name == role.name), career_matches[0])

    existing = [s for s in role.required_skills + role.preferred_skills if s in candidate_skills]
    missing_items: List[SkillGapItem] = []

    order = 1
    for skill in role.required_skills:
        if skill not in candidate_skills:
            difficulty = SKILL_DIFFICULTY.get(skill, "Moderate")
            idea = role.project_ideas.get(
                skill, f"Build a focused mini-project applying {skill} in a {role.name} workflow."
            )
            missing_items.append(
                SkillGapItem(
                    skill_name=skill,
                    priority="High",
                    difficulty=difficulty,  # type: ignore[arg-type]
                    suggested_order=order,
                    reason=f"Core requirement for {role.name} roles.",
                    practical_project_idea=idea,
                )
            )
            order += 1

    for idx, skill in enumerate(role.preferred_skills):
        if skill not in candidate_skills:
            priority = "Medium" if idx < 3 else "Low"
            difficulty = SKILL_DIFFICULTY.get(skill, "Moderate")
            idea = role.project_ideas.get(
                skill, f"Extend an existing repository by integrating {skill}."
            )
            missing_items.append(
                SkillGapItem(
                    skill_name=skill,
                    priority=priority,  # type: ignore[arg-type]
                    difficulty=difficulty,  # type: ignore[arg-type]
                    suggested_order=order,
                    reason=f"Commonly requested preferred skill for {role.name}.",
                    practical_project_idea=idea,
                )
            )
            order += 1

    high_items = [m for m in missing_items if m.priority == "High"]
    med_items = [m for m in missing_items if m.priority == "Medium"]
    low_items = [m for m in missing_items if m.priority == "Low"]

    immediate = [
        f"Master {item.skill_name} ({item.difficulty}) — {item.reason}"
        for item in (high_items[:3] if high_items else med_items[:2])
    ]
    if not immediate:
        immediate = [
            f"Deepen demonstrated proof for {', '.join(existing[:3]) or role.name} via tested GitHub projects."
        ]

    short_term = [
        f"Learn {item.skill_name} and apply it in small coding exercises."
        for item in (high_items[3:] + med_items[:3])[:3]
    ]
    if not short_term:
        short_term = ["Practice role-specific interview problems and write unit tests for existing repos."]

    intermediate = [
        f"Add {item.skill_name} to bridge towards production-ready {role.name} workflows."
        for item in (med_items[3:] + low_items)[:3]
    ]
    if not intermediate:
        intermediate = ["Containerize projects, document architecture in READMEs, and add CI checks."]

    portfolio_projects = list(
        dict.fromkeys(
            [item.practical_project_idea for item in missing_items[:3]]
            + list(role.project_ideas.values())[:2]
        )
    )[:4]

    roadmap = LearningRoadmap(
        immediate_priorities=immediate,
        short_term_goals=short_term,
        intermediate_goals=intermediate,
        portfolio_projects=portfolio_projects,
    )

    return SkillGapReport(
        target_role=role.name,
        existing_skills=existing,
        missing_skills=missing_items,
        roadmap=roadmap,
        match_percentage=role_match.match_percentage,
        readiness_status=role_match.readiness_status,
    )


def _polish_bullet_rule_based(original: str, role_name: str) -> Tuple[str, str]:
    """Strengthen phrasing of an existing bullet strictly without inventing metrics."""
    clean = original.strip().rstrip(".")
    low = clean.lower()

    improved = clean
    rationale_parts: List[str] = []

    for weak in WEAK_OPENERS:
        if low.startswith(weak):
            rest = clean[len(weak) :].strip()
            improved = f"Developed and implemented {rest}"
            rationale_parts.append("Replaced passive opener with an engineering action verb.")
            break
    else:
        first_word = clean.split()[0].lower() if clean.split() else ""
        if first_word not in ACTION_VERBS:
            improved = f"Engineered {clean[0].lower() + clean[1:]}" if len(clean) > 1 else clean
            rationale_parts.append("Led with a concrete action verb for stronger recruiter scanability.")

    if not improved.endswith("."):
        improved += "."

    if "result" not in low and "outcome" not in low and not re.search(r"\d+%|\d+x", low):
        rationale_parts.append(
            f"Aligned phrasing for {role_name}; add your own verified outcome or scale only if measured."
        )
    else:
        rationale_parts.append("Preserved your original verified figures while tightening clarity.")

    return improved, " ".join(rationale_parts)


def build_improvement_studio(
    resume: ExtractedResume,
    target_role: str,
    skills: Optional[List[SkillEvidence]] = None,
    ai_result: Optional[AIAnalysisResult] = None,
) -> ImprovementStudioResult:
    """Create grounded before-and-after suggestions for Resume Improvement Studio."""
    skill_list = skills if skills is not None else extract_skills_intelligence(resume)
    role = CAREER_ROLES.get(target_role, CAREER_ROLES["Software Developer"])
    top_skills = [s.skill_name for s in skill_list[:5]]

    # 1. Headline options grounded in actual skills & experience
    skills_str = ", ".join(top_skills[:3]) if top_skills else "Software Engineering"
    level_label = "Aspiring" if not resume.work_experience else "Experienced"
    headlines = [
        f"{level_label} {role.name} | {skills_str}",
        f"{role.name} Candidate — Skilled in {skills_str}",
    ]
    if ai_result and ai_result.suggested_headline:
        headlines.insert(0, ai_result.suggested_headline)

    # 2. Professional summary rewrite
    original_summary = resume.summary_text or "(No professional summary section detected in resume)"
    if ai_result and ai_result.improved_summary:
        improved_summary = ai_result.improved_summary
        summary_rationale = "AI-refined summary grounded strictly in extracted skills and projects."
    else:
        exp_phrase = (
            f"with practical experience from {len(resume.internships) + len(resume.work_experience)} role(s)"
            if (resume.internships or resume.work_experience)
            else f"with hands-on project experience across {len(resume.projects)} project(s)"
            if resume.projects
            else "building foundational technical projects"
        )
        improved_summary = (
            f"{role.name} candidate {exp_phrase} using {skills_str}. "
            f"Focused on writing maintainable code, solving practical problems, and contributing effectively to engineering teams."
        )
        summary_rationale = "Adds a clear role focus and anchors on verified resume technologies without fabricating metrics."

    summary_rw = BeforeAfterRewrite(
        section="Professional Summary",
        original=original_summary,
        improved=improved_summary,
        rationale=summary_rationale,
    )

    # 3. Project rewrites
    project_rewrites: List[BeforeAfterRewrite] = []
    if ai_result and ai_result.project_improvements:
        project_rewrites.extend(ai_result.project_improvements[:4])
    else:
        for proj in resume.projects[:4]:
            imp, rat = _polish_bullet_rule_based(proj, role.name)
            project_rewrites.append(
                BeforeAfterRewrite(
                    section="Projects",
                    original=proj,
                    improved=imp,
                    rationale=rat,
                )
            )

    # 4. Internship rewrites
    internship_rewrites: List[BeforeAfterRewrite] = []
    for intern in resume.internships[:3]:
        imp, rat = _polish_bullet_rule_based(intern, role.name)
        internship_rewrites.append(
            BeforeAfterRewrite(
                section="Internships",
                original=intern,
                improved=imp,
                rationale=rat,
            )
        )

    # 5. Achievement rewrites
    achievement_rewrites: List[BeforeAfterRewrite] = []
    for ach in resume.achievements[:3]:
        imp, rat = _polish_bullet_rule_based(ach, role.name)
        achievement_rewrites.append(
            BeforeAfterRewrite(
                section="Achievements",
                original=ach,
                improved=imp,
                rationale=rat,
            )
        )

    # 6. Technical skills organization
    skills_org: Dict[str, List[str]] = {}
    for sk in skill_list:
        skills_org.setdefault(sk.category, []).append(sk.skill_name)

    # 7. Missing sections & keywords
    ats_report = analyze_ats_and_keywords(resume, role.name, skill_list)

    engine_mode = "Gemini AI + Rule-Based Grounding" if ai_result else "Rule-Based Studio"
    return ImprovementStudioResult(
        headline_options=list(dict.fromkeys(headlines)),
        summary_rewrite=summary_rw,
        project_rewrites=project_rewrites,
        internship_rewrites=internship_rewrites,
        achievement_rewrites=achievement_rewrites,
        skills_organization=skills_org,
        missing_sections=ats_report.missing_sections,
        recommended_keywords=ats_report.missing_keywords[:12],
        engine_mode=engine_mode,
    )
