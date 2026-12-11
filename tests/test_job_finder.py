"""Tests for mocked job API responses, filtering, sorting, URL checks, expired status, and match scoring."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from src.config import AppConfig
from src.job_finder import (
    clear_job_cache,
    fetch_remotive_jobs,
    filter_and_sort_jobs,
    score_job_against_resume,
    search_live_jobs,
)
from src.models import ExtractedResume, JobListing


def _mock_response(status_code: int, json_data: object) -> MagicMock:
    m = MagicMock()
    m.status_code = status_code
    m.json.return_value = json_data
    m.raise_for_status.return_value = None
    return m


def test_remotive_successful_and_missing_url_and_expired() -> None:
    payload = {
        "jobs": [
            {
                "id": 101,
                "title": "Python Backend Developer",
                "company_name": "Acme Tech",
                "url": "https://remotive.com/remote-jobs/software-dev/python-backend-101",
                "job_type": "full_time",
                "publication_date": "2026-12-01T10:00:00",
                "candidate_required_location": "Worldwide",
                "salary": "$70k - $90k",
                "tags": ["python", "fastapi", "postgresql"],
                "description": "<p>Build Python FastAPI microservices with PostgreSQL and Docker.</p>",
            },
            {
                "id": 102,
                "title": "Legacy Job Without URL",
                "company_name": "Ghost Corp",
                "url": "https://ghostcorp.example.com/",  # bare homepage -> rejected!
                "job_type": "full_time",
                "publication_date": "2026-11-20T10:00:00",
                "description": "Python role",
            },
            {
                "id": 103,
                "title": "Expired Python Intern",
                "company_name": "OldLabs",
                "url": "https://remotive.com/remote-jobs/software-dev/expired-103",
                "job_type": "internship",
                "expired": True,
                "publication_date": "2025-01-01T10:00:00",
                "description": "Python internship",
            },
        ]
    }
    with patch("src.job_finder.requests.get", return_value=_mock_response(200, payload)):
        jobs, status = fetch_remotive_jobs("python")

    assert status.status == "ok"
    assert len(jobs) == 3
    assert jobs[0].apply_url is not None
    assert jobs[0].listing_status == "Active"
    assert jobs[1].apply_url is None
    assert jobs[1].listing_status == "Unavailable"
    assert jobs[2].listing_status == "Expired"


def test_empty_and_invalid_job_api_responses() -> None:
    with patch("src.job_finder.requests.get", return_value=_mock_response(200, {"jobs": []})):
        jobs, status = fetch_remotive_jobs("python")
        assert jobs == []
        assert status.status == "empty"

    with patch("src.job_finder.requests.get", return_value=_mock_response(200, {"jobs": "bad-type"})):
        jobs, status = fetch_remotive_jobs("python")
        assert jobs == []
        assert status.status == "error"


def test_job_match_filtering_and_sorting(sample_extracted_resume: ExtractedResume) -> None:
    j1 = JobListing(
        job_uid="1",
        title="Python FastAPI Backend Developer",
        company="CloudScale",
        location="Remote",
        work_mode="Remote",
        job_type="Full-time",
        salary="$80,000",
        experience_level="Entry / Junior",
        posted_date="2026-12-01",
        posted_timestamp=1796083200.0,
        description="Looking for Python, FastAPI, PostgreSQL, Docker, PyTest, Git.",
        source_platform="Remotive",
        apply_url="https://example.com/jobs/1",
        listing_status="Active",
    )
    j2 = JobListing(
        job_uid="2",
        title="Senior Rust Systems Engineer",
        company="LowLevel",
        location="Berlin",
        work_mode="On-site",
        job_type="Full-time",
        salary="Not disclosed",
        experience_level="Senior",
        posted_date="2026-12-05",
        posted_timestamp=1796428800.0,
        description="Requires Rust, Kubernetes, Terraform, C++.",
        source_platform="Arbeitnow",
        apply_url="https://example.com/jobs/2",
        listing_status="Active",
    )
    j3 = JobListing(
        job_uid="3",
        title="Backend Intern",
        company="OldCo",
        location="Remote",
        work_mode="Remote",
        job_type="Internship",
        salary="Not disclosed",
        experience_level="Internship / Fresher",
        posted_date="2026-10-01",
        posted_timestamp=1790812800.0,
        description="Python SQL internship",
        source_platform="Jobicy",
        apply_url="https://example.com/jobs/3",
        listing_status="Expired",
    )

    scored = [score_job_against_resume(j, sample_extracted_resume) for j in (j1, j2, j3)]
    assert scored[0].match_percentage > scored[1].match_percentage
    assert "Python" in scored[0].matching_skills

    best_sorted = filter_and_sort_jobs(scored, hide_expired=True, sort_by="Best match")
    assert len(best_sorted) == 2
    assert best_sorted[0].job_uid == "1"

    newest_sorted = filter_and_sort_jobs(scored, hide_expired=True, sort_by="Newest listings")
    assert newest_sorted[0].job_uid == "2"

    remote_sal = filter_and_sort_jobs(scored, work_modes=["Remote"], salary_only=True)
    assert [x.job_uid for x in remote_sal] == ["1"]


def test_search_live_jobs_handles_network_failure_gracefully(sample_extracted_resume: ExtractedResume) -> None:
    clear_job_cache()
    cfg = AppConfig(jobicy_api_enabled=True)
    with patch("src.job_finder.requests.get", side_effect=ConnectionError("offline")):
        resp = search_live_jobs("python", cfg, resume=sample_extracted_resume, use_cache=False)
    assert resp.any_reachable is False
    assert resp.jobs == []
