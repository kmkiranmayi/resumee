"""Real job discovery via permitted APIs (Arbeitnow, Remotive, Jobicy, Adzuna) with caching, filtering, and personalized resume matching."""

from __future__ import annotations

import hashlib
import html
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus, urlparse

import requests

from src.config import AppConfig
from src.knowledge_base import CAREER_ROLES, SKILL_TAXONOMY
from src.models import ExtractedResume, JobListing

_JOB_CACHE: Dict[str, Tuple[float, List[JobListing], List["SourceFetchStatus"]]] = {}
CACHE_TTL_SECONDS = 600  # 10 minutes


@dataclass
class SourceFetchStatus:
    """Status report for an individual job API source."""

    source: str
    status: str  # "ok", "rate_limited", "disabled", "error", "empty"
    count: int = 0
    message: str = ""


@dataclass
class JobSearchResponse:
    """Aggregated response from live job search APIs."""

    jobs: List[JobListing] = field(default_factory=list)
    sources: List[SourceFetchStatus] = field(default_factory=list)
    from_cache: bool = False
    any_reachable: bool = False


def clear_job_cache() -> None:
    """Clear in-memory job API cache (useful for manual refresh or testing)."""
    _JOB_CACHE.clear()


def _clean_html(raw: Optional[str]) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", unescaped)
    return re.sub(r"\s+", " ", text).strip()


def _validate_apply_url(url: Optional[str]) -> Optional[str]:
    """Return URL only if it is a valid http(s) link pointing to a specific path (not just a bare homepage)."""
    if not url or not isinstance(url, str):
        return None
    clean = url.strip()
    parsed = urlparse(clean)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    # Reject bare homepages like https://example.com or https://example.com/
    if parsed.path in {"", "/"} and not parsed.query:
        return None
    return clean


def _parse_iso_or_epoch(value: Any) -> Tuple[str, float]:
    """Normalize ISO timestamps or Unix epochs into (YYYY-MM-DD, epoch)."""
    if value is None or value == "":
        return "", 0.0
    if isinstance(value, (int, float)):
        try:
            dt = datetime.fromtimestamp(float(value), tz=timezone.utc)
            return dt.strftime("%Y-%m-%d"), float(value)
        except Exception:
            return "", 0.0
    raw = str(value).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(raw[:25], fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.strftime("%Y-%m-%d"), dt.timestamp()
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%d"), dt.timestamp()
    except Exception:
        return raw[:10], 0.0


def _detect_listing_status(item: Dict[str, Any], apply_url: Optional[str]) -> str:
    if item.get("expired") is True or str(item.get("status", "")).lower() in {"expired", "closed", "inactive"}:
        return "Expired"
    exp_raw = item.get("expires_at") or item.get("expiration_date")
    if exp_raw:
        _, exp_ts = _parse_iso_or_epoch(exp_raw)
        if exp_ts > 0 and exp_ts < time.time():
            return "Expired"
    if not apply_url:
        return "Unavailable"
    return "Active"


def _normalize_work_mode(text: str, remote_flag: Optional[bool] = None) -> str:
    low = text.lower()
    if "hybrid" in low:
        return "Hybrid"
    if remote_flag is True or "remote" in low or "work from home" in low or "anywhere" in low:
        return "Remote"
    if "on-site" in low or "onsite" in low or "in-office" in low:
        return "On-site"
    if remote_flag is False:
        return "On-site"
    return "Unspecified"


def _normalize_job_type(raw: Any, title: str = "", desc: str = "") -> str:
    combined = f"{raw or ''} {title} {desc[:250]}".lower()
    if "intern" in combined:
        return "Internship"
    if "part_time" in combined or "part-time" in combined or "part time" in combined:
        return "Part-time"
    if "contract" in combined or "freelance" in combined:
        return "Contract"
    if "full_time" in combined or "full-time" in combined or "full time" in combined or "permanent" in combined:
        return "Full-time"
    return "Unspecified"


def _infer_experience_level(title: str, desc: str, explicit_level: str = "") -> str:
    combined = f"{explicit_level} {title} {desc[:400]}".lower()
    if "intern" in combined or "trainee" in combined:
        return "Internship / Fresher"
    if any(k in combined for k in ("junior", "entry level", "entry-level", "fresher", "0-2 years", "graduate")):
        return "Entry / Junior"
    if any(k in combined for k in ("senior", "sr.", "lead", "principal", "staff", "5+ years", "7+ years")):
        return "Senior"
    if any(k in combined for k in ("mid", "intermediate", "2+ years", "3+ years")):
        return "Mid-Level"
    return explicit_level.strip() or "Not specified"


def _make_uid(source: str, raw_id: Any, title: str, company: str) -> str:
    seed = f"{source}|{raw_id}|{title}|{company}"
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]


def _extract_skills_from_job_text(text: str) -> List[str]:
    low = text.lower()
    found: List[str] = []
    for skill_name, (_, aliases) in SKILL_TAXONOMY.items():
        for alias in aliases:
            escaped = re.escape(alias.lower())
            if re.search(rf"(?<![A-Za-z0-9+#.]){escaped}(?![A-Za-z0-9+#.])", low):
                found.append(skill_name)
                break
    return found


def fetch_arbeitnow_jobs(query: str, timeout: int = 12) -> Tuple[List[JobListing], SourceFetchStatus]:
    """Fetch public active listings from Arbeitnow API (no auth required)."""
    url = "https://www.arbeitnow.com/api/job-board-api"
    try:
        resp = requests.get(url, timeout=timeout, headers={"Accept": "application/json"})
        if resp.status_code == 429:
            return [], SourceFetchStatus("Arbeitnow", "rate_limited", 0, "Arbeitnow rate limit reached; try again shortly.")
        resp.raise_for_status()
        payload = resp.json()
        raw_items = payload.get("data", []) if isinstance(payload, dict) else []
        if not isinstance(raw_items, list):
            return [], SourceFetchStatus("Arbeitnow", "error", 0, "Unexpected response schema from Arbeitnow.")

        q_tokens = [t.lower() for t in re.split(r"\s+", query.strip()) if len(t) >= 2]
        jobs: List[JobListing] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            company = str(item.get("company_name") or "").strip()
            if not title or not company:
                continue
            desc = _clean_html(item.get("description"))
            tags = [str(t) for t in (item.get("tags") or []) if t]
            searchable = f"{title} {company} {' '.join(tags)} {desc}".lower()
            if q_tokens and not any(tok in searchable for tok in q_tokens):
                continue

            apply_url = _validate_apply_url(item.get("url"))
            listing_status = _detect_listing_status(item, apply_url)
            posted_date, posted_ts = _parse_iso_or_epoch(item.get("created_at"))
            location = str(item.get("location") or ("Remote" if item.get("remote") else "Unspecified")).strip()
            work_mode = _normalize_work_mode(f"{location} {' '.join(tags)}", item.get("remote"))
            job_types_raw = " ".join(item.get("job_types") or [])
            job_type = _normalize_job_type(job_types_raw, title, desc)

            jobs.append(
                JobListing(
                    job_uid=_make_uid("Arbeitnow", item.get("slug"), title, company),
                    title=title,
                    company=company,
                    location=location,
                    work_mode=work_mode,  # type: ignore[arg-type]
                    job_type=job_type,  # type: ignore[arg-type]
                    salary="Not disclosed",
                    experience_level=_infer_experience_level(title, desc),
                    posted_date=posted_date,
                    posted_timestamp=posted_ts,
                    description=desc[:2000],
                    source_platform="Arbeitnow",
                    apply_url=apply_url,
                    listing_status=listing_status,  # type: ignore[arg-type]
                    tags=tags[:12],
                )
            )
            if len(jobs) >= 25:
                break

        status_flag = "ok" if jobs else "empty"
        msg = f"Fetched {len(jobs)} matching listing(s)." if jobs else "No Arbeitnow matches for current query."
        return jobs, SourceFetchStatus("Arbeitnow", status_flag, len(jobs), msg)
    except requests.exceptions.Timeout:
        return [], SourceFetchStatus("Arbeitnow", "error", 0, "Arbeitnow request timed out.")
    except Exception as exc:
        return [], SourceFetchStatus("Arbeitnow", "error", 0, f"Arbeitnow unavailable: {exc}")


def fetch_remotive_jobs(query: str, timeout: int = 12) -> Tuple[List[JobListing], SourceFetchStatus]:
    """Fetch remote tech vacancies from Remotive public API."""
    url = "https://remotive.com/api/remote-jobs"
    params: Dict[str, Any] = {"limit": 30}
    if query.strip():
        params["search"] = query.strip()

    try:
        resp = requests.get(url, params=params, timeout=timeout, headers={"Accept": "application/json"})
        if resp.status_code == 429:
            return [], SourceFetchStatus("Remotive", "rate_limited", 0, "Remotive rate limit reached; try again later.")
        resp.raise_for_status()
        payload = resp.json()
        raw_items = payload.get("jobs", []) if isinstance(payload, dict) else []
        if not isinstance(raw_items, list):
            return [], SourceFetchStatus("Remotive", "error", 0, "Unexpected response format from Remotive.")

        jobs: List[JobListing] = []
        for item in raw_items[:30]:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            company = str(item.get("company_name") or "").strip()
            if not title or not company:
                continue

            desc = _clean_html(item.get("description"))
            apply_url = _validate_apply_url(item.get("url"))
            listing_status = _detect_listing_status(item, apply_url)
            posted_date, posted_ts = _parse_iso_or_epoch(item.get("publication_date"))
            location = str(item.get("candidate_required_location") or "Worldwide (Remote)").strip()
            salary = str(item.get("salary") or "").strip() or "Not disclosed"
            tags = [str(t) for t in (item.get("tags") or []) if t]
            job_type = _normalize_job_type(item.get("job_type"), title, desc)

            jobs.append(
                JobListing(
                    job_uid=_make_uid("Remotive", item.get("id"), title, company),
                    title=title,
                    company=company,
                    location=location,
                    work_mode="Remote",
                    job_type=job_type,  # type: ignore[arg-type]
                    salary=salary,
                    experience_level=_infer_experience_level(title, desc),
                    posted_date=posted_date,
                    posted_timestamp=posted_ts,
                    description=desc[:2000],
                    source_platform="Remotive",
                    apply_url=apply_url,
                    listing_status=listing_status,  # type: ignore[arg-type]
                    tags=tags[:12],
                )
            )

        status_flag = "ok" if jobs else "empty"
        msg = f"Fetched {len(jobs)} listing(s)." if jobs else "No Remotive matches found."
        return jobs, SourceFetchStatus("Remotive", status_flag, len(jobs), msg)
    except requests.exceptions.Timeout:
        return [], SourceFetchStatus("Remotive", "error", 0, "Remotive request timed out.")
    except Exception as exc:
        return [], SourceFetchStatus("Remotive", "error", 0, f"Remotive unavailable: {exc}")


def fetch_jobicy_jobs(
    query: str,
    enabled: bool = True,
    timeout: int = 12,
) -> Tuple[List[JobListing], SourceFetchStatus]:
    """Fetch remote jobs from Jobicy v2 API when enabled."""
    if not enabled:
        return [], SourceFetchStatus("Jobicy", "disabled", 0, "Disabled via JOBICY_API_ENABLED setting.")

    url = "https://jobicy.com/api/v2/remote-jobs"
    params: Dict[str, Any] = {"count": 25}
    if query.strip():
        params["tag"] = query.strip().split()[0]

    try:
        resp = requests.get(url, params=params, timeout=timeout, headers={"Accept": "application/json"})
        if resp.status_code == 429:
            return [], SourceFetchStatus("Jobicy", "rate_limited", 0, "Jobicy rate limit reached.")
        resp.raise_for_status()
        payload = resp.json()
        raw_items = payload.get("jobs", []) if isinstance(payload, dict) else []
        if not isinstance(raw_items, list):
            return [], SourceFetchStatus("Jobicy", "error", 0, "Unexpected response schema from Jobicy.")

        jobs: List[JobListing] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            title = html.unescape(str(item.get("jobTitle") or "").strip())
            company = html.unescape(str(item.get("companyName") or "").strip())
            if not title or not company:
                continue
            desc = _clean_html(item.get("jobDescription") or item.get("jobExcerpt"))
            apply_url = _validate_apply_url(item.get("url"))
            listing_status = _detect_listing_status(item, apply_url)
            posted_date, posted_ts = _parse_iso_or_epoch(item.get("pubDate"))
            location = str(item.get("jobGeo") or "Remote").strip()

            sal_min = item.get("annualSalaryMin")
            sal_max = item.get("annualSalaryMax")
            curr = item.get("salaryCurrency") or "USD"
            salary = "Not disclosed"
            if sal_min or sal_max:
                salary = f"{curr} {sal_min or '?'} - {sal_max or '?'}"

            job_type_raw = item.get("jobType")
            if isinstance(job_type_raw, list):
                job_type_raw = " ".join(str(x) for x in job_type_raw)

            jobs.append(
                JobListing(
                    job_uid=_make_uid("Jobicy", item.get("id"), title, company),
                    title=title,
                    company=company,
                    location=location,
                    work_mode="Remote",
                    job_type=_normalize_job_type(job_type_raw, title, desc),  # type: ignore[arg-type]
                    salary=salary,
                    salary_min=float(sal_min) if isinstance(sal_min, (int, float)) else None,
                    salary_max=float(sal_max) if isinstance(sal_max, (int, float)) else None,
                    experience_level=_infer_experience_level(title, desc, str(item.get("jobLevel") or "")),
                    posted_date=posted_date,
                    posted_timestamp=posted_ts,
                    description=desc[:2000],
                    source_platform="Jobicy",
                    apply_url=apply_url,
                    listing_status=listing_status,  # type: ignore[arg-type]
                    tags=[str(item.get("jobIndustry") or "Tech")] if item.get("jobIndustry") else [],
                )
            )

        status_flag = "ok" if jobs else "empty"
        msg = f"Fetched {len(jobs)} listing(s)." if jobs else "No Jobicy matches found."
        return jobs, SourceFetchStatus("Jobicy", status_flag, len(jobs), msg)
    except requests.exceptions.Timeout:
        return [], SourceFetchStatus("Jobicy", "error", 0, "Jobicy request timed out.")
    except Exception as exc:
        return [], SourceFetchStatus("Jobicy", "error", 0, f"Jobicy unavailable: {exc}")


def fetch_adzuna_jobs(
    query: str,
    config: AppConfig,
    country: str = "in",
    page: int = 1,
) -> Tuple[List[JobListing], SourceFetchStatus]:
    """Fetch jobs from Adzuna REST API when ADZUNA_APP_ID & ADZUNA_APP_KEY are configured."""
    if not config.is_adzuna_configured:
        return [], SourceFetchStatus(
            "Adzuna",
            "disabled",
            0,
            "Adzuna credentials not configured (set ADZUNA_APP_ID and ADZUNA_APP_KEY for regional jobs).",
        )

    safe_country = country.lower() if country.lower() in {"in", "us", "gb", "ca", "au", "de", "sg"} else "in"
    url = f"https://api.adzuna.com/v1/api/jobs/{safe_country}/search/{max(1, page)}"
    params = {
        "app_id": config.adzuna_app_id,
        "app_key": config.adzuna_app_key,
        "what": query.strip() or "software developer",
        "results_per_page": 20,
        "content-type": "application/json",
    }

    try:
        resp = requests.get(url, params=params, timeout=config.job_api_timeout_seconds)
        if resp.status_code == 429:
            return [], SourceFetchStatus("Adzuna", "rate_limited", 0, "Adzuna rate limit reached.")
        if resp.status_code in {401, 403}:
            return [], SourceFetchStatus("Adzuna", "error", 0, "Adzuna API credentials rejected (401/403).")
        resp.raise_for_status()
        payload = resp.json()
        raw_items = payload.get("results", []) if isinstance(payload, dict) else []
        if not isinstance(raw_items, list):
            return [], SourceFetchStatus("Adzuna", "error", 0, "Unexpected Adzuna response format.")

        jobs: List[JobListing] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            title = _clean_html(item.get("title"))
            company = str((item.get("company") or {}).get("display_name") or "Company").strip()
            location = str((item.get("location") or {}).get("display_name") or safe_country.upper()).strip()
            desc = _clean_html(item.get("description"))
            apply_url = _validate_apply_url(item.get("redirect_url"))
            listing_status = _detect_listing_status(item, apply_url)
            posted_date, posted_ts = _parse_iso_or_epoch(item.get("created"))

            sal_min = item.get("salary_min")
            sal_max = item.get("salary_max")
            salary = "Not disclosed"
            if sal_min or sal_max:
                salary = f"{int(sal_min):,} - {int(sal_max):,}" if (sal_min and sal_max) else f"{int(sal_min or sal_max):,}"

            job_type = _normalize_job_type(
                f"{item.get('contract_time', '')} {item.get('contract_type', '')}",
                title,
                desc,
            )

            jobs.append(
                JobListing(
                    job_uid=_make_uid("Adzuna", item.get("id"), title, company),
                    title=title,
                    company=company,
                    location=location,
                    work_mode=_normalize_work_mode(f"{title} {location} {desc[:200]}"),  # type: ignore[arg-type]
                    job_type=job_type,  # type: ignore[arg-type]
                    salary=salary,
                    salary_min=float(sal_min) if isinstance(sal_min, (int, float)) else None,
                    salary_max=float(sal_max) if isinstance(sal_max, (int, float)) else None,
                    experience_level=_infer_experience_level(title, desc),
                    posted_date=posted_date,
                    posted_timestamp=posted_ts,
                    description=desc[:2000],
                    source_platform="Adzuna",
                    apply_url=apply_url,
                    listing_status=listing_status,  # type: ignore[arg-type]
                    tags=[str((item.get("category") or {}).get("label") or "")],
                )
            )

        status_flag = "ok" if jobs else "empty"
        msg = f"Fetched {len(jobs)} Adzuna listing(s)." if jobs else "No Adzuna matches found."
        return jobs, SourceFetchStatus("Adzuna", status_flag, len(jobs), msg)
    except requests.exceptions.Timeout:
        return [], SourceFetchStatus("Adzuna", "error", 0, "Adzuna request timed out.")
    except Exception as exc:
        return [], SourceFetchStatus("Adzuna", "error", 0, f"Adzuna error: {exc}")


def score_job_against_resume(job: JobListing, resume: Optional[ExtractedResume]) -> JobListing:
    """Compute personalized match percentage comparing job requirements against candidate resume."""
    if resume is None:
        return job

    candidate_skills = set(resume.technical_skills)
    job_corpus = f"{job.title} {' '.join(job.tags)} {job.description}"
    job_skills = _extract_skills_from_job_text(job_corpus)

    # Also match against target role definition if job title matches one
    for role_name, role_def in CAREER_ROLES.items():
        if role_name.lower() in job.title.lower():
            for req in role_def.required_skills:
                if req not in job_skills:
                    job_skills.append(req)
            break

    matching = [s for s in job_skills if s in candidate_skills]
    missing = [s for s in job_skills if s not in candidate_skills]

    # Weighted match: Skills overlap (65%), Title/role relevance (15%), Experience fit (10%), Location/Education (10%)
    if job_skills:
        skill_score = (len(matching) / len(job_skills)) * 65.0
    else:
        # Fallback token overlap if job description lists few taxonomy tokens
        resume_tokens = set(re.findall(r"[a-z]{3,}", resume.raw_text.lower()))
        title_tokens = set(re.findall(r"[a-z]{3,}", job.title.lower()))
        overlap = len(resume_tokens & title_tokens)
        skill_score = min(45.0, overlap * 15.0)

    # Title alignment (15%)
    title_low = job.title.lower()
    title_bonus = 0.0
    if any(sk.lower() in title_low for sk in candidate_skills):
        title_bonus = 15.0
    elif any(word in resume.raw_text.lower() for word in title_low.split() if len(word) >= 4):
        title_bonus = 9.0

    # Experience level fit (10%)
    has_work = len(resume.work_experience) > 0
    has_intern = len(resume.internships) > 0
    exp_low = job.experience_level.lower()
    exp_bonus = 7.0
    if "intern" in exp_low or "entry" in exp_low or "fresher" in exp_low:
        exp_bonus = 10.0
    elif "senior" in exp_low and not has_work:
        exp_bonus = 2.0
    elif has_work or has_intern:
        exp_bonus = 9.0

    # Education & location fit (10%)
    edu_loc_bonus = 5.0 if resume.education else 2.0
    if job.work_mode == "Remote":
        edu_loc_bonus += 5.0
    elif resume.location and resume.location.split(",")[0].lower() in job.location.lower():
        edu_loc_bonus += 5.0
    else:
        edu_loc_bonus += 2.5

    total_match = round(min(100.0, skill_score + title_bonus + exp_bonus + edu_loc_bonus), 1)
    rationale = (
        f"Matched {len(matching)}/{len(job_skills)} identified job skills"
        if job_skills
        else "Evaluated via role title, experience level, and education fit"
    )

    return job.model_copy(
        update={
            "matching_skills": matching,
            "missing_skills": missing,
            "match_percentage": total_match,
            "match_rationale": rationale,
        }
    )


def search_live_jobs(
    query: str,
    config: AppConfig,
    resume: Optional[ExtractedResume] = None,
    country: str = "in",
    use_cache: bool = True,
) -> JobSearchResponse:
    """Query enabled live job APIs, deduplicate, cache, and score against resume."""
    cache_key = f"{query.strip().lower()}|{country.lower()}|{config.is_adzuna_configured}|{config.jobicy_api_enabled}"
    now = time.time()

    if use_cache and cache_key in _JOB_CACHE:
        cached_ts, cached_jobs, cached_sources = _JOB_CACHE[cache_key]
        if now - cached_ts < CACHE_TTL_SECONDS:
            scored = [score_job_against_resume(j, resume) for j in cached_jobs]
            return JobSearchResponse(
                jobs=scored,
                sources=cached_sources,
                from_cache=True,
                any_reachable=any(s.status in {"ok", "empty"} for s in cached_sources),
            )

    all_jobs: List[JobListing] = []
    sources: List[SourceFetchStatus] = []

    adzuna_jobs, adzuna_status = fetch_adzuna_jobs(query, config, country=country)
    sources.append(adzuna_status)
    all_jobs.extend(adzuna_jobs)

    remotive_jobs, remotive_status = fetch_remotive_jobs(query, timeout=config.job_api_timeout_seconds)
    sources.append(remotive_status)
    all_jobs.extend(remotive_jobs)

    jobicy_jobs, jobicy_status = fetch_jobicy_jobs(
        query, enabled=config.jobicy_api_enabled, timeout=config.job_api_timeout_seconds
    )
    sources.append(jobicy_status)
    all_jobs.extend(jobicy_jobs)

    arbeitnow_jobs, arbeitnow_status = fetch_arbeitnow_jobs(query, timeout=config.job_api_timeout_seconds)
    sources.append(arbeitnow_status)
    all_jobs.extend(arbeitnow_jobs)

    # Deduplicate by normalized (title, company)
    deduped: List[JobListing] = []
    seen = set()
    for job in all_jobs:
        sig = (job.title.lower(), job.company.lower())
        if sig not in seen:
            seen.add(sig)
            deduped.append(job)

    any_reachable = any(s.status in {"ok", "empty"} for s in sources)
    if any_reachable:
        _JOB_CACHE[cache_key] = (now, deduped, sources)

    scored = [score_job_against_resume(j, resume) for j in deduped]
    return JobSearchResponse(
        jobs=scored,
        sources=sources,
        from_cache=False,
        any_reachable=any_reachable,
    )


def filter_and_sort_jobs(
    jobs: List[JobListing],
    job_types: Optional[List[str]] = None,
    work_modes: Optional[List[str]] = None,
    location_query: str = "",
    role_query: str = "",
    experience_filter: str = "All",
    salary_only: bool = False,
    hide_expired: bool = False,
    sort_by: str = "Best match",
) -> List[JobListing]:
    """Apply user filters and sorting deterministically."""
    filtered: List[JobListing] = []
    loc_q = location_query.strip().lower()
    role_q = role_query.strip().lower()

    for job in jobs:
        if hide_expired and job.listing_status == "Expired":
            continue
        if job_types and job.job_type not in job_types:
            continue
        if work_modes and job.work_mode not in work_modes:
            continue
        if loc_q and loc_q not in job.location.lower():
            continue
        if role_q:
            haystack = f"{job.title} {job.company} {' '.join(job.tags)} {job.description[:400]}".lower()
            if role_q not in haystack:
                continue
        if experience_filter != "All" and experience_filter.lower() not in job.experience_level.lower():
            continue
        if salary_only and (not job.salary or job.salary.lower() == "not disclosed"):
            continue
        filtered.append(job)

    if sort_by == "Newest listings":
        filtered.sort(key=lambda j: (j.posted_timestamp, j.match_percentage), reverse=True)
    else:
        filtered.sort(key=lambda j: (j.match_percentage, j.posted_timestamp), reverse=True)

    return filtered


def build_external_search_links(role: str, location: str = "") -> Dict[str, str]:
    """Generate legitimate direct search URLs on major job boards as honest fallback."""
    q = quote_plus(role.strip() or "Software Developer")
    loc = quote_plus(location.strip()) if location.strip() else ""
    links = {
        "LinkedIn Jobs": f"https://www.linkedin.com/jobs/search/?keywords={q}" + (f"&location={loc}" if loc else ""),
        "Indeed": f"https://www.indeed.com/jobs?q={q}" + (f"&l={loc}" if loc else ""),
        "Wellfound": f"https://wellfound.com/jobs?q={q}",
        "Naukri": f"https://www.naukri.com/{quote_plus(role.strip().lower().replace(' ', '-'))}-jobs",
        "Internshala": f"https://internshala.com/internships/keywords-{quote_plus(role.strip().lower())}/",
    }
    return links
