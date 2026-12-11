"""SQLite persistence for saved jobs, analysis history, opt-in candidate profiles, and PDF report metadata."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.models import InterviewSessionSummary, JobListing, SavedJobRecord

VALID_JOB_STATUSES = ("Interested", "Applied", "Interview", "Rejected", "Offer")


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


class DatabaseManager:
    """Thread-safe parameterized SQLite repository."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    candidate_name TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    target_role TEXT NOT NULL,
                    overall_score REAL NOT NULL,
                    ats_score REAL NOT NULL,
                    keyword_coverage REAL NOT NULL,
                    engine_mode TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS candidate_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    candidate_name TEXT NOT NULL,
                    email TEXT,
                    location TEXT,
                    target_role TEXT NOT NULL,
                    skills_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS saved_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_uid TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    location TEXT NOT NULL,
                    work_mode TEXT NOT NULL,
                    job_type TEXT NOT NULL,
                    salary TEXT NOT NULL,
                    experience_level TEXT NOT NULL,
                    posted_date TEXT NOT NULL,
                    match_percentage REAL NOT NULL,
                    matching_skills_json TEXT NOT NULL,
                    missing_skills_json TEXT NOT NULL,
                    source_platform TEXT NOT NULL,
                    apply_url TEXT,
                    listing_status TEXT NOT NULL DEFAULT 'Active',
                    status TEXT NOT NULL DEFAULT 'Interested',
                    notes TEXT NOT NULL DEFAULT '',
                    saved_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS report_metadata (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    candidate_name TEXT NOT NULL,
                    target_role TEXT NOT NULL,
                    overall_score REAL NOT NULL,
                    file_name TEXT NOT NULL,
                    generated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS interview_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    candidate_name TEXT NOT NULL,
                    target_role TEXT NOT NULL,
                    interview_type TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    question_count INTEGER NOT NULL,
                    overall_score REAL NOT NULL,
                    readiness_verdict TEXT NOT NULL,
                    engine_mode TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    # ------------------------------------------------------------------
    # Saved Jobs & Application Tracking
    # ------------------------------------------------------------------
    def save_job(self, job: JobListing, status: str = "Interested", notes: str = "") -> int:
        if status not in VALID_JOB_STATUSES:
            raise ValueError(f"Invalid job status: {status}")
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO saved_jobs (
                    job_uid, title, company, location, work_mode, job_type,
                    salary, experience_level, posted_date, match_percentage,
                    matching_skills_json, missing_skills_json, source_platform,
                    apply_url, listing_status, status, notes, saved_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_uid) DO UPDATE SET
                    match_percentage = excluded.match_percentage,
                    matching_skills_json = excluded.matching_skills_json,
                    missing_skills_json = excluded.missing_skills_json,
                    listing_status = excluded.listing_status,
                    updated_at = excluded.updated_at
                """,
                (
                    job.job_uid,
                    job.title,
                    job.company,
                    job.location,
                    job.work_mode,
                    job.job_type,
                    job.salary,
                    job.experience_level,
                    job.posted_date,
                    float(job.match_percentage),
                    json.dumps(job.matching_skills),
                    json.dumps(job.missing_skills),
                    job.source_platform,
                    job.apply_url,
                    job.listing_status,
                    status,
                    notes.strip(),
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT id FROM saved_jobs WHERE job_uid = ?", (job.job_uid,)
            ).fetchone()
            return int(row["id"]) if row else 0

    def get_saved_jobs(self, status_filter: Optional[str] = None) -> List[SavedJobRecord]:
        query = "SELECT * FROM saved_jobs"
        params: tuple[Any, ...] = ()
        if status_filter and status_filter in VALID_JOB_STATUSES:
            query += " WHERE status = ?"
            params = (status_filter,)
        query += " ORDER BY updated_at DESC, id DESC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()

        records: List[SavedJobRecord] = []
        for row in rows:
            records.append(
                SavedJobRecord(
                    id=row["id"],
                    job_uid=row["job_uid"],
                    title=row["title"],
                    company=row["company"],
                    location=row["location"],
                    work_mode=row["work_mode"],
                    job_type=row["job_type"],
                    salary=row["salary"],
                    experience_level=row["experience_level"],
                    posted_date=row["posted_date"],
                    match_percentage=row["match_percentage"],
                    matching_skills=json.loads(row["matching_skills_json"] or "[]"),
                    missing_skills=json.loads(row["missing_skills_json"] or "[]"),
                    source_platform=row["source_platform"],
                    apply_url=row["apply_url"],
                    listing_status=row["listing_status"],
                    status=row["status"],
                    notes=row["notes"] or "",
                    saved_at=row["saved_at"],
                    updated_at=row["updated_at"],
                )
            )
        return records

    def is_job_saved(self, job_uid: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM saved_jobs WHERE job_uid = ?", (job_uid,)
            ).fetchone()
            return row is not None

    def update_saved_job_status(
        self,
        job_uid: str,
        status: str,
        notes: Optional[str] = None,
    ) -> bool:
        if status not in VALID_JOB_STATUSES:
            raise ValueError(f"Unsupported application status '{status}'.")
        now = _utc_now()
        with self._connect() as conn:
            if notes is not None:
                cur = conn.execute(
                    "UPDATE saved_jobs SET status = ?, notes = ?, updated_at = ? WHERE job_uid = ?",
                    (status, notes.strip(), now, job_uid),
                )
            else:
                cur = conn.execute(
                    "UPDATE saved_jobs SET status = ?, updated_at = ? WHERE job_uid = ?",
                    (status, now, job_uid),
                )
            conn.commit()
            return cur.rowcount > 0

    def delete_saved_job(self, job_uid: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM saved_jobs WHERE job_uid = ?", (job_uid,))
            conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Analysis History & Opt-in Profile & Report Metadata
    # ------------------------------------------------------------------
    def save_analysis_history(
        self,
        candidate_name: str,
        file_name: str,
        target_role: str,
        overall_score: float,
        ats_score: float,
        keyword_coverage: float,
        engine_mode: str,
        summary_data: Dict[str, Any],
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO analysis_history (
                    candidate_name, file_name, target_role, overall_score,
                    ats_score, keyword_coverage, engine_mode, summary_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    candidate_name,
                    file_name,
                    target_role,
                    float(overall_score),
                    float(ats_score),
                    float(keyword_coverage),
                    engine_mode,
                    json.dumps(summary_data),
                    _utc_now(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid or 0)

    def get_analysis_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM analysis_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        out: List[Dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["summary"] = json.loads(item.pop("summary_json", "{}"))
            out.append(item)
        return out

    def delete_analysis_history_item(self, record_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM analysis_history WHERE id = ?", (record_id,))
            conn.commit()
            return cur.rowcount > 0

    def save_candidate_profile(
        self,
        candidate_name: str,
        email: Optional[str],
        location: Optional[str],
        target_role: str,
        skills: List[str],
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO candidate_profiles (
                    candidate_name, email, location, target_role, skills_json, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    candidate_name,
                    email or "",
                    location or "",
                    target_role,
                    json.dumps(skills),
                    _utc_now(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid or 0)

    def get_saved_profiles(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM candidate_profiles ORDER BY id DESC LIMIT 10"
            ).fetchall()
        results: List[Dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["skills"] = json.loads(d.pop("skills_json", "[]"))
            results.append(d)
        return results

    def log_report_metadata(
        self,
        candidate_name: str,
        target_role: str,
        overall_score: float,
        file_name: str,
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO report_metadata (
                    candidate_name, target_role, overall_score, file_name, generated_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (candidate_name, target_role, float(overall_score), file_name, _utc_now()),
            )
            conn.commit()
            return int(cur.lastrowid or 0)

    def get_report_history(self, limit: int = 15) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM report_metadata ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def save_interview_session(self, summary: InterviewSessionSummary) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO interview_sessions (
                    candidate_name, target_role, interview_type, difficulty,
                    question_count, overall_score, readiness_verdict, engine_mode,
                    summary_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    summary.candidate_name,
                    summary.target_role,
                    summary.interview_type,
                    summary.difficulty,
                    len(summary.evaluations),
                    float(summary.overall_score),
                    summary.readiness_verdict,
                    summary.engine_mode,
                    summary.model_dump_json(),
                    _utc_now(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid or 0)

    def get_interview_sessions(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM interview_sessions ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        out: List[Dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["summary"] = json.loads(item.pop("summary_json", "{}"))
            out.append(item)
        return out

    def delete_interview_session(self, session_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM interview_sessions WHERE id = ?", (session_id,))
            conn.commit()
            return cur.rowcount > 0

    def clear_all_data(self) -> None:
        """Delete all saved candidate data, analysis history, saved jobs, interviews, and report metadata."""
        with self._connect() as conn:
            conn.execute("DELETE FROM analysis_history")
            conn.execute("DELETE FROM candidate_profiles")
            conn.execute("DELETE FROM saved_jobs")
            conn.execute("DELETE FROM report_metadata")
            conn.execute("DELETE FROM interview_sessions")
            conn.commit()
