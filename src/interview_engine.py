"""Live AI Video Interview Engine: resume-grounded question generation, delivery telemetry, and answer evaluation."""

from __future__ import annotations

import re
import uuid
from typing import Dict, List, Optional, Tuple

from src.config import AppConfig
from src.gemini_client import (
    evaluate_interview_answer_with_ai,
    generate_interview_questions_with_ai,
)
from src.knowledge_base import CAREER_ROLES
from src.models import (
    AnswerEvaluation,
    DeliveryTelemetry,
    ExtractedResume,
    InterviewQuestion,
    InterviewSessionSummary,
)

INTERVIEW_TYPES = [
    "Mixed (Full Mock Interview)",
    "Technical Round",
    "Project Deep-Dive",
    "Behavioral / HR (STAR)",
    "Rapid Fire",
]

INTERVIEW_DIFFICULTIES = [
    "Fresher / Intern",
    "Entry / Junior",
    "Mid-Level",
]

FILLER_PATTERNS = [
    r"\bum+\b",
    r"\buh+\b",
    r"\ber+\b",
    r"\byou know\b",
    r"\bbasically\b",
    r"\bliterally\b",
    r"\bactually\b",
    r"\bsort of\b",
    r"\bkind of\b",
    r"\bi mean\b",
]

STAR_MARKERS = [
    "situation",
    "context",
    "task",
    "goal",
    "problem",
    "built",
    "designed",
    "implemented",
    "resolved",
    "optimized",
    "result",
    "outcome",
    "learned",
    "impact",
    "because",
]

ROLE_QUESTION_BANK: Dict[str, List[Tuple[str, List[str], str]]] = {
    "Python Developer": [
        (
            "Explain the difference between lists, tuples, sets, and dictionaries in Python, and when you choose each for performance.",
            ["mutability", "hashable", "O(1)", "lookup", "memory"],
            "How would you handle unhashable items when deduplicating records?",
        ),
        (
            "How do decorators, generators, and context managers work in Python? Give a practical backend example.",
            ["yield", "iterator", "__enter__", "wrapper", "memory"],
            "What happens if an exception occurs inside a with-block?",
        ),
        (
            "Design a clean REST API endpoint in FastAPI or Flask with input validation, error handling, and unit tests.",
            ["validation", "pydantic", "status code", "pytest", "exception"],
            "How would you mock external database calls in PyTest?",
        ),
    ],
    "Data Analyst": [
        (
            "Explain the difference between WHERE and HAVING in SQL, and how window functions like ROW_NUMBER or RANK help in cohort analysis.",
            ["aggregation", "group by", "partition", "window", "filter"],
            "How do you handle duplicate rows before joining large tables?",
        ),
        (
            "Walk through how you clean messy real-world datasets in Pandas before building KPI dashboards.",
            ["missing values", "null", "duplicates", "outliers", "dtypes"],
            "How do you decide between dropping vs imputing missing values?",
        ),
    ],
    "Data Scientist": [
        (
            "How do you prevent data leakage during cross-validation and feature engineering?",
            ["train test split", "pipeline", "scaler", "cross-validation", "leakage"],
            "Which metric would you pick for a heavily imbalanced fraud dataset and why?",
        ),
        (
            "Compare bias-variance tradeoff across linear models, random forests, and gradient boosting (XGBoost).",
            ["overfitting", "underfitting", "regularization", "variance", "ensemble"],
            "How do you tune regularization hyperparameters systematically?",
        ),
    ],
    "AI/ML Engineer": [
        (
            "How do you take a trained machine learning or LLM pipeline from a notebook into a reliable production API?",
            ["fastapi", "latency", "validation", "monitoring", "versioning"],
            "How would you handle prompt injection or model drift in production?",
        ),
        (
            "Explain Retrieval-Augmented Generation (RAG): chunking, embeddings, retrieval quality, and hallucination checks.",
            ["embeddings", "vector", "chunking", "context", "evaluation"],
            "How do you measure whether retrieved chunks actually answer the query?",
        ),
    ],
    "Frontend Developer": [
        (
            "Explain React state vs props, re-rendering behavior, and how you avoid unnecessary re-renders or stale closures.",
            ["state", "props", "hooks", "useeffect", "memoization"],
            "How do you structure API loading and error states cleanly?",
        ),
        (
            "How do you ensure accessibility (a11y), responsive layouts, and strong Core Web Vitals on a web app?",
            ["semantic html", "aria", "responsive", "contrast", "performance"],
            "How would you debug a slow initial page load?",
        ),
    ],
    "Backend Developer": [
        (
            "How do you design secure authentication with JWT/OAuth, password hashing, and role-based access control?",
            ["hash", "bcrypt", "token", "expiration", "authorization"],
            "How do you handle token revocation if a user logs out or compromises a key?",
        ),
        (
            "When would you add Redis caching, database indexing, or background job queues to scale an API?",
            ["index", "cache", "ttl", "invalidation", "queue"],
            "What trade-offs come with aggressive caching?",
        ),
    ],
}

BEHAVIORAL_QUESTIONS: List[Tuple[str, List[str], str]] = [
    (
        "Tell me about a challenging bug or technical obstacle you faced in a project or internship. How did you diagnose and resolve it?",
        ["root cause", "debugging", "logs", "fix", "learned"],
        "If you encountered that issue again today, what preventative test or safeguard would you add?",
    ),
    (
        "Describe a time you had to learn a new technology quickly under a deadline. What was your approach?",
        ["documentation", "prototype", "trade-offs", "delivered", "outcome"],
        "What part of that technology took the longest to master?",
    ),
    (
        "How do you handle conflicting feedback during a code review or team project?",
        ["collaboration", "communication", "trade-off", "data", "resolution"],
        "Can you share an example where you changed your mind after reviewing someone else's suggestion?",
    ),
]


def _clamp(val: float, low: float = 0.0, high: float = 10.0) -> float:
    return round(max(low, min(high, val)), 2)


def _normalize_category(raw: str) -> str:
    low = (raw or "").strip().lower()
    if "intro" in low:
        return "Introduction"
    if "project" in low:
        return "Project Deep-Dive"
    if "behav" in low or "hr" in low:
        return "Behavioral"
    if "system" in low or "scenario" in low or "design" in low:
        return "Scenario / System Design"
    return "Technical"


def generate_interview_questions(
    target_role: str,
    interview_type: str = "Mixed (Full Mock Interview)",
    difficulty: str = "Entry / Junior",
    count: int = 5,
    config: Optional[AppConfig] = None,
    resume: Optional[ExtractedResume] = None,
    use_ai: bool = True,
) -> Tuple[List[InterviewQuestion], str, Optional[str]]:
    """Generate tailored interview questions using Gemini AI or deterministic resume-aware fallback."""
    safe_count = max(3, min(7, int(count)))
    safe_diff = difficulty if difficulty in INTERVIEW_DIFFICULTIES else "Entry / Junior"

    # Attempt Gemini AI generation when configured
    if use_ai and config is not None and config.is_gemini_configured:
        ai_res = generate_interview_questions_with_ai(
            target_role=target_role,
            interview_type=interview_type,
            difficulty=safe_diff,
            count=safe_count,
            config=config,
            resume=resume,
        )
        if ai_res.success and ai_res.data and ai_res.data.questions:
            questions: List[InterviewQuestion] = []
            for idx, item in enumerate(ai_res.data.questions[:safe_count], start=1):
                questions.append(
                    InterviewQuestion(
                        question_id=f"q-{idx}-{uuid.uuid4().hex[:6]}",
                        index=idx,
                        category=_normalize_category(item.category),  # type: ignore[arg-type]
                        prompt=item.prompt.strip(),
                        expected_topics=item.expected_topics[:6],
                        difficulty=safe_diff,  # type: ignore[arg-type]
                        follow_up_hint=item.follow_up_hint.strip(),
                    )
                )
            return questions, ai_res.engine_label, None
        fallback_note = ai_res.error_message
    else:
        fallback_note = None

    # Deterministic Resume-Aware & Role-Aware Question Generator
    role_def = CAREER_ROLES.get(target_role, CAREER_ROLES["Software Developer"])
    pool: List[Tuple[str, str, List[str], str]] = []

    top_skills = ", ".join(resume.technical_skills[:4]) if (resume and resume.technical_skills) else ", ".join(role_def.required_skills[:3])
    pool.append(
        (
            "Introduction",
            f"Walk me through your background and why you are interested in a {role_def.name} role, highlighting your hands-on work with {top_skills}.",
            role_def.required_skills[:3] + ["motivation", "projects"],
            "Which of those technologies do you feel strongest in right now?",
        )
    )

    # Project deep-dive grounded in actual uploaded projects/internships
    if resume and (resume.projects or resume.internships):
        first_proj = (resume.projects + resume.internships)[0][:150]
        pool.append(
            (
                "Project Deep-Dive",
                f"In your resume you mentioned: \"{first_proj}\". Explain the architecture, your specific technical decisions, and one trade-off or challenge you solved.",
                ["architecture", "trade-offs", "testing", "data flow", "outcome"],
                "How would you scale or improve that project if traffic grew 10x?",
            )
        )
        if len(resume.projects) > 1:
            second_proj = resume.projects[1][:140]
            pool.append(
                (
                    "Project Deep-Dive",
                    f"Tell me about your other project: \"{second_proj}\". How did you validate correctness and handle edge cases?",
                    ["edge cases", "validation", "debugging", "design"],
                    "What would you refactor first if you revisited that codebase?",
                )
            )
    else:
        pool.append(
            (
                "Project Deep-Dive",
                f"Describe the most complex {role_def.name} project or technical assignment you have built end-to-end, including tools used and key challenges.",
                role_def.required_skills[:3] + ["architecture", "debugging"],
                "How did you test your implementation?",
            )
        )

    # Role-specific technical questions
    bank_items = ROLE_QUESTION_BANK.get(
        role_def.name,
        [
            (
                f"Explain core principles of {', '.join(role_def.required_skills[:3])} and how they fit together in a production {role_def.name} workflow.",
                role_def.required_skills[:4],
                "What common pitfalls do beginners run into here?",
            ),
            (
                f"How do you approach debugging, automated testing, and version control when building {role_def.name} deliverables?",
                ["git", "testing", "debugging", "logging"],
                "Describe a time a test caught an issue before release.",
            ),
        ],
    )
    for q_text, topics, hint in bank_items:
        pool.append(("Technical", q_text, topics, hint))

    # Behavioral STAR questions
    for b_text, b_topics, b_hint in BEHAVIORAL_QUESTIONS:
        pool.append(("Behavioral", b_text, b_topics, b_hint))

    # Scenario / System Design question
    pool.append(
        (
            "Scenario / System Design",
            f"Suppose you are asked to design and ship a reliable feature as a {role_def.name} within one sprint using {', '.join(role_def.required_skills[:3])}. How would you break down requirements, data/API contracts, and testing?",
            ["requirements", "api", "database", "testing", "monitoring"],
            "How would you handle failures or unexpected invalid inputs?",
        )
    )

    # Filter/prioritize by requested interview_type
    if interview_type == "Technical Round":
        ordered = [p for p in pool if p[0] in {"Technical", "Scenario / System Design", "Project Deep-Dive"}] + [p for p in pool if p[0] == "Introduction"]
    elif interview_type == "Project Deep-Dive":
        ordered = [p for p in pool if p[0] in {"Project Deep-Dive", "Introduction", "Technical"}]
    elif interview_type == "Behavioral / HR (STAR)":
        ordered = [p for p in pool if p[0] in {"Behavioral", "Introduction", "Project Deep-Dive"}]
    else:
        ordered = pool

    selected = ordered[:safe_count]
    questions = [
        InterviewQuestion(
            question_id=f"q-{idx}-{uuid.uuid4().hex[:6]}",
            index=idx,
            category=cat,  # type: ignore[arg-type]
            prompt=prompt,
            expected_topics=topics,
            difficulty=safe_diff,  # type: ignore[arg-type]
            follow_up_hint=hint,
        )
        for idx, (cat, prompt, topics, hint) in enumerate(selected, start=1)
    ]

    return questions, "Rule-Based Interview Engine", fallback_note


def compute_delivery_telemetry(
    transcript: str,
    duration_sec: float = 0.0,
    camera_active: bool = False,
    mic_active: bool = False,
    lighting_score: float = 0.0,
    presence_score: float = 0.0,
) -> DeliveryTelemetry:
    """Calculate objective speaking pace (WPM), filler-word frequency, and camera presence signals."""
    words = re.findall(r"[A-Za-z0-9'+-]+", transcript or "")
    wc = len(words)
    safe_dur = max(0.0, float(duration_sec))
    wpm = round((wc / safe_dur) * 60.0, 1) if safe_dur >= 2.0 and wc > 0 else 0.0

    low = (transcript or "").lower()
    fillers_found: List[str] = []
    filler_count = 0
    for pat in FILLER_PATTERNS:
        hits = re.findall(pat, low)
        if hits:
            filler_count += len(hits)
            fillers_found.append(hits[0])

    return DeliveryTelemetry(
        duration_sec=round(safe_dur, 1),
        word_count=wc,
        speaking_wpm=wpm,
        filler_word_count=filler_count,
        filler_words_found=list(dict.fromkeys(fillers_found)),
        camera_active=bool(camera_active),
        mic_active=bool(mic_active),
        lighting_score=_clamp(lighting_score),
        presence_score=_clamp(presence_score),
    )


def _score_delivery(telemetry: DeliveryTelemetry) -> Tuple[float, List[str], List[str]]:
    """Score speaking delivery, pacing, filler discipline, and live camera presence out of 10."""
    score = 6.5
    strengths: List[str] = []
    notes: List[str] = []

    if telemetry.word_count >= 35:
        score += 1.0
        strengths.append(f"Provided a well-developed answer ({telemetry.word_count} words).")
    elif telemetry.word_count < 15:
        score -= 2.0
        notes.append("Answer was very brief; aim for 45-120 seconds with concrete details.")

    if telemetry.speaking_wpm > 0:
        if 110 <= telemetry.speaking_wpm <= 165:
            score += 1.2
            strengths.append(f"Natural speaking pace ({telemetry.speaking_wpm:.0f} WPM).")
        elif telemetry.speaking_wpm > 185:
            score -= 0.8
            notes.append(f"Speaking pace is fast ({telemetry.speaking_wpm:.0f} WPM); pause briefly between key points.")
        elif telemetry.speaking_wpm < 90:
            score -= 0.5
            notes.append(f"Speaking pace is slow ({telemetry.speaking_wpm:.0f} WPM); maintain steady conversational energy.")

    if telemetry.filler_word_count == 0 and telemetry.word_count >= 15:
        score += 0.6
        strengths.append("Minimal filler words detected.")
    elif telemetry.filler_word_count >= 3:
        score -= min(1.5, telemetry.filler_word_count * 0.35)
        notes.append(
            f"Detected {telemetry.filler_word_count} filler word(s) ({', '.join(telemetry.filler_words_found[:4])}); replace with silent pauses."
        )

    if telemetry.camera_active:
        if telemetry.presence_score >= 6.0 and telemetry.lighting_score >= 5.0:
            score += 0.7
            strengths.append("Clear camera framing and lighting during video response.")
        else:
            notes.append("Improve front lighting and camera centering for sharper interview presence.")

    return _clamp(score), strengths, notes


def evaluate_interview_answer(
    question: InterviewQuestion,
    transcript: str,
    target_role: str,
    telemetry: DeliveryTelemetry,
    config: Optional[AppConfig] = None,
    audio_bytes: Optional[bytes] = None,
    audio_mime: str = "audio/wav",
    use_ai: bool = True,
    resume: Optional[ExtractedResume] = None,
    previous_answers: Optional[List[Tuple[str, str]]] = None,
) -> Tuple[AnswerEvaluation, Optional[str]]:
    """Evaluate a candidate's live interview answer via Gemini AI (multimodal/text) or Rule-Based rubric."""
    clean_transcript = (transcript or "").strip()
    delivery_score, del_strengths, del_notes = _score_delivery(telemetry)
    fallback_note: Optional[str] = None

    if use_ai and config is not None and config.is_gemini_configured and (clean_transcript or audio_bytes):
        ai_res = evaluate_interview_answer_with_ai(
            question_text=question.prompt,
            question_category=question.category,
            expected_topics=question.expected_topics,
            target_role=target_role,
            transcript=clean_transcript,
            config=config,
            audio_bytes=audio_bytes,
            audio_mime=audio_mime,
            resume=resume,
            previous_answers=previous_answers,
        )
        if ai_res.success and ai_res.data:
            payload = ai_res.data
            final_transcript = clean_transcript or payload.transcribed_answer or "(Audio response evaluated by Gemini)"
            if not clean_transcript and payload.transcribed_answer:
                telemetry = compute_delivery_telemetry(
                    payload.transcribed_answer,
                    duration_sec=telemetry.duration_sec,
                    camera_active=telemetry.camera_active,
                    mic_active=telemetry.mic_active,
                    lighting_score=telemetry.lighting_score,
                    presence_score=telemetry.presence_score,
                )
                delivery_score, del_strengths, del_notes = _score_delivery(telemetry)

            tech = _clamp(payload.technical_score)
            comm = _clamp(payload.communication_score)
            struct = _clamp(payload.structure_score)
            overall = _clamp(tech * 0.35 + comm * 0.25 + struct * 0.20 + delivery_score * 0.20)

            return (
                AnswerEvaluation(
                    question_id=question.question_id,
                    question_text=question.prompt,
                    category=question.category,
                    transcript=final_transcript,
                    technical_score=tech,
                    communication_score=comm,
                    structure_score=struct,
                    delivery_score=delivery_score,
                    overall_score=overall,
                    strengths=(payload.strengths + del_strengths)[:5],
                    improvements=(payload.improvements + del_notes)[:5],
                    missing_concepts=payload.missing_concepts[:5],
                    coaching_tip=payload.coaching_tip or "Keep anchoring answers in concrete examples.",
                    sample_strong_answer=payload.sample_strong_answer,
                    follow_up_question=payload.follow_up_question or question.follow_up_hint,
                    telemetry=telemetry,
                    engine_mode=ai_res.engine_label,
                ),
                None,
            )
        fallback_note = ai_res.error_message

    # Rule-Based Deterministic Evaluation Fallback
    low = clean_transcript.lower()
    words = re.findall(r"[A-Za-z0-9'+-]+", low)
    wc = len(words)

    matched_topics = [t for t in question.expected_topics if t.lower() in low]
    missing_topics = [t for t in question.expected_topics if t.lower() not in low]
    topic_ratio = (len(matched_topics) / len(question.expected_topics)) if question.expected_topics else 0.5

    # Technical Depth (0-10)
    tech_base = 3.0 if wc >= 12 else 1.5
    tech_score = _clamp(tech_base + topic_ratio * 5.2 + (1.5 if wc >= 45 else 0.6 if wc >= 25 else 0.0))

    # Communication & Clarity (0-10)
    sentences = [s for s in re.split(r"[.!?]+", clean_transcript) if len(s.strip()) > 3]
    comm_score = _clamp(
        3.5
        + (2.5 if wc >= 35 else 1.2 if wc >= 18 else 0.0)
        + (2.0 if len(sentences) >= 2 else 0.8)
        + max(0.0, 2.0 - telemetry.filler_word_count * 0.5)
    )

    # STAR / Structure Score (0-10)
    star_hits = sum(1 for m in STAR_MARKERS if m in low)
    struct_score = _clamp(3.0 + min(4.5, star_hits * 1.1) + (2.0 if len(sentences) >= 3 else 0.5))

    overall = _clamp(tech_score * 0.35 + comm_score * 0.25 + struct_score * 0.20 + delivery_score * 0.20)

    strengths = list(del_strengths)
    if matched_topics:
        strengths.insert(0, f"Covered key concepts: {', '.join(matched_topics[:4])}.")
    if star_hits >= 2:
        strengths.append("Used structured action/outcome phrasing in your explanation.")
    if not strengths:
        strengths.append("Response captured and evaluated cleanly.")

    improvements = list(del_notes)
    if missing_topics:
        improvements.insert(0, f"Address missing expected concepts: {', '.join(missing_topics[:4])}.")
    if star_hits < 2:
        improvements.append("Structure your answer using Situation/Problem → Action/Implementation → Outcome.")

    coaching_tip = (
        f"Aim for a 60-90 second response covering {', '.join(question.expected_topics[:3]) or 'specific tools and outcomes'}."
    )
    sample_answer = (
        f"Sample Structure ({question.category}): Start by stating the core concept or context directly, "
        f"walk through specific implementation details covering {', '.join(question.expected_topics[:3]) or 'your stack'}, "
        "and close with the verified outcome or trade-off you observed."
    )

    return (
        AnswerEvaluation(
            question_id=question.question_id,
            question_text=question.prompt,
            category=question.category,
            transcript=clean_transcript or "(Empty response submitted)",
            technical_score=tech_score,
            communication_score=comm_score,
            structure_score=struct_score,
            delivery_score=delivery_score,
            overall_score=overall,
            strengths=strengths[:5],
            improvements=improvements[:5],
            missing_concepts=missing_topics[:5],
            coaching_tip=coaching_tip,
            sample_strong_answer=sample_answer,
            follow_up_question=question.follow_up_hint or "Can you share a concrete edge case or trade-off for your approach?",
            telemetry=telemetry,
            engine_mode="Rule-Based Interview Engine",
        ),
        fallback_note,
    )


def summarize_interview_session(
    candidate_name: str,
    target_role: str,
    interview_type: str,
    difficulty: str,
    evaluations: List[AnswerEvaluation],
) -> InterviewSessionSummary:
    """Aggregate per-question scores into an overall interview readiness scorecard."""
    if not evaluations:
        return InterviewSessionSummary(
            candidate_name=candidate_name,
            target_role=target_role,
            interview_type=interview_type,
            difficulty=difficulty,
            overall_score=0.0,
            readiness_verdict="Incomplete Session",
            category_averages={},
            evaluations=[],
        )

    n = len(evaluations)
    avg_tech = round(sum(e.technical_score for e in evaluations) / n, 2)
    avg_comm = round(sum(e.communication_score for e in evaluations) / n, 2)
    avg_struct = round(sum(e.structure_score for e in evaluations) / n, 2)
    avg_del = round(sum(e.delivery_score for e in evaluations) / n, 2)
    overall = round(sum(e.overall_score for e in evaluations) / n, 2)

    if overall >= 8.0:
        verdict = "Strong Hire Signal"
    elif overall >= 6.5:
        verdict = "Interview Ready"
    elif overall >= 4.8:
        verdict = "Developing — Practice Recommended"
    else:
        verdict = "Needs Preparation"

    strengths = list(dict.fromkeys(s for e in evaluations for s in e.strengths))[:5]
    improvements = list(dict.fromkeys(i for e in evaluations for i in e.improvements))[:5]
    engines = {e.engine_mode for e in evaluations}
    engine_label = next(iter(engines)) if len(engines) == 1 else "Hybrid (Gemini AI + Rule-Based)"

    return InterviewSessionSummary(
        candidate_name=candidate_name,
        target_role=target_role,
        interview_type=interview_type,
        difficulty=difficulty,
        overall_score=overall,
        readiness_verdict=verdict,
        category_averages={
            "Technical Accuracy": avg_tech,
            "Communication & Clarity": avg_comm,
            "Structure (STAR)": avg_struct,
            "Delivery & Presence": avg_del,
        },
        evaluations=evaluations,
        top_strengths=strengths,
        priority_improvements=improvements,
        engine_mode=engine_label,
    )


def format_interview_transcript_markdown(summary: InterviewSessionSummary) -> str:
    """Export complete interview Q&A, scores, and coaching notes as clean Markdown."""
    lines = [
        f"# AI Live Video Interview Report — {summary.candidate_name}",
        f"- **Target Role:** {summary.target_role}",
        f"- **Round Type:** {summary.interview_type} ({summary.difficulty})",
        f"- **Overall Score:** {summary.overall_score:.1f} / 10",
        f"- **Verdict:** {summary.readiness_verdict}",
        f"- **Engine:** {summary.engine_mode}",
        f"- **Date:** {summary.created_at}",
        "",
        "## Dimension Averages",
    ]
    for k, v in summary.category_averages.items():
        lines.append(f"- {k}: {v:.2f} / 10")

    lines.append("\n## Question-by-Question Breakdown")
    for idx, ev in enumerate(summary.evaluations, start=1):
        lines.extend(
            [
                f"### Q{idx} ({ev.category}) — Score: {ev.overall_score:.1f}/10",
                f"**Question:** {ev.question_text}",
                f"**Answer:** {ev.transcript}",
                f"**Delivery:** {ev.telemetry.word_count} words | {ev.telemetry.speaking_wpm:.0f} WPM | {ev.telemetry.filler_word_count} filler(s)",
                f"**Coaching Tip:** {ev.coaching_tip}",
                "",
            ]
        )
    return "\n".join(lines)
