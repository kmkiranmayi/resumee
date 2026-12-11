"""Tests for SQLite persistence of saved jobs, application tracking, history, and deletion."""

from __future__ import annotations

from pathlib import Path

from src.database import DatabaseManager
from src.models import InterviewSessionSummary, JobListing


def _sample_job(uid: str = "job-001") -> JobListing:
    return JobListing(
        job_uid=uid,
        title="Backend Python Engineer",
        company="DataForge",
        location="Remote",
        work_mode="Remote",
        job_type="Full-time",
        salary="$75,000",
        experience_level="Entry / Junior",
        posted_date="2026-12-01",
        posted_timestamp=1796083200.0,
        description="Python FastAPI PostgreSQL",
        source_platform="Remotive",
        apply_url="https://remotive.com/jobs/123",
        listing_status="Active",
        matching_skills=["Python", "FastAPI"],
        missing_skills=["Kubernetes"],
        match_percentage=82.5,
    )


def test_database_save_retrieve_update_delete_job(tmp_db_path: Path) -> None:
    db = DatabaseManager(tmp_db_path)
    job = _sample_job()

    row_id = db.save_job(job)
    assert row_id > 0
    assert db.is_job_saved("job-001") is True

    saved = db.get_saved_jobs()
    assert len(saved) == 1
    assert saved[0].title == "Backend Python Engineer"
    assert saved[0].status == "Interested"

    updated = db.update_saved_job_status("job-001", "Applied", notes="Submitted via portal")
    assert updated is True

    applied = db.get_saved_jobs(status_filter="Applied")
    assert len(applied) == 1
    assert applied[0].notes == "Submitted via portal"

    deleted = db.delete_saved_job("job-001")
    assert deleted is True
    assert db.get_saved_jobs() == []


def test_database_history_and_clear_all(tmp_db_path: Path) -> None:
    db = DatabaseManager(tmp_db_path)
    db.save_job(_sample_job("job-a"))
    db.save_analysis_history(
        candidate_name="Priya Sharma",
        file_name="resume.pdf",
        target_role="Python Developer",
        overall_score=7.8,
        ats_score=84.0,
        keyword_coverage=72.0,
        engine_mode="Rule-Based Engine",
        summary_data={"skills_count": 12},
    )
    db.log_report_metadata("Priya Sharma", "Python Developer", 7.8, "Priya_Report.pdf")
    db.save_interview_session(
        InterviewSessionSummary(
            candidate_name="Priya Sharma",
            target_role="Python Developer",
            interview_type="Technical Round",
            difficulty="Entry / Junior",
            overall_score=8.1,
            readiness_verdict="Strong Hire Signal",
            category_averages={"Technical Accuracy": 8.2},
            evaluations=[],
        )
    )

    assert len(db.get_analysis_history()) == 1
    assert len(db.get_report_history()) == 1
    assert len(db.get_interview_sessions()) == 1

    db.clear_all_data()
    assert db.get_saved_jobs() == []
    assert db.get_analysis_history() == []
    assert db.get_report_history() == []
    assert db.get_interview_sessions() == []
