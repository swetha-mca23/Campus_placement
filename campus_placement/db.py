"""Database access layer for the Campus Placement Assistance Agent."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = str(Path(__file__).resolve().parent / "campus_placement.db")


def get_db_path(db_path: str | None = None) -> str:
    """Resolve the SQLite database path."""
    return db_path or os.environ.get("CAMPUS_PLACEMENT_DB", DEFAULT_DB_PATH)


@contextmanager
def get_connection(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a read-only-friendly SQLite connection with Row factory."""
    resolved = get_db_path(db_path)
    conn = sqlite3.connect(resolved)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    """Convert sqlite3.Row objects to plain dictionaries."""
    return [dict(row) for row in rows]


def get_student(student_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch a single student by ID."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE student_id = ?",
            (student_id,),
        ).fetchone()
        return dict(row) if row else None


def get_student_by_name(name: str, db_path: str | None = None) -> dict[str, Any] | None:
    """Fetch a single student by case-insensitive name."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE LOWER(student_name) = LOWER(?)",
            (name.strip(),),
        ).fetchone()
        return dict(row) if row else None


def list_students(db_path: str | None = None) -> list[dict[str, Any]]:
    """Return all students."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM students ORDER BY student_id").fetchall()
        return rows_to_dicts(rows)


def list_companies_with_roles(db_path: str | None = None) -> list[dict[str, Any]]:
    """Return all companies joined with their job roles."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                c.company_id,
                c.company_name,
                c.location,
                c.website,
                jr.role_id,
                jr.job_title,
                jr.job_description,
                jr.package_lpa
            FROM companies c
            LEFT JOIN job_roles jr ON c.company_id = jr.company_id
            ORDER BY c.company_id, jr.role_id
            """
        ).fetchall()
        return rows_to_dicts(rows)


def get_company_details(company_name: str, db_path: str | None = None) -> list[dict[str, Any]]:
    """Return company, job roles, and eligibility criteria for a company name."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                c.company_id,
                c.company_name,
                c.location,
                c.website,
                jr.role_id,
                jr.job_title,
                jr.job_description,
                jr.package_lpa,
                ec.criteria_id,
                ec.min_cgpa,
                ec.eligible_department,
                ec.max_backlogs
            FROM companies c
            LEFT JOIN job_roles jr ON c.company_id = jr.company_id
            LEFT JOIN eligibility_criteria ec ON jr.role_id = ec.role_id
            WHERE LOWER(c.company_name) = LOWER(?)
            ORDER BY jr.role_id, ec.eligible_department
            """,
            (company_name.strip(),),
        ).fetchall()
        return rows_to_dicts(rows)


def get_all_eligibility_rules(db_path: str | None = None) -> list[dict[str, Any]]:
    """Return all job roles with company info and eligibility criteria."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                c.company_id,
                c.company_name,
                c.location,
                jr.role_id,
                jr.job_title,
                jr.job_description,
                jr.package_lpa,
                ec.min_cgpa,
                ec.eligible_department,
                ec.max_backlogs
            FROM companies c
            JOIN job_roles jr ON c.company_id = jr.company_id
            JOIN eligibility_criteria ec ON jr.role_id = ec.role_id
            ORDER BY c.company_name, jr.role_id, ec.eligible_department
            """
        ).fetchall()
        return rows_to_dicts(rows)


def get_student_applications(student_id: int, db_path: str | None = None) -> list[dict[str, Any]]:
    """Return all applications for a student with company and role info."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                a.application_id,
                a.student_id,
                a.role_id,
                a.application_date,
                a.application_status,
                c.company_name,
                c.location,
                jr.job_title,
                jr.package_lpa
            FROM applications a
            JOIN job_roles jr ON a.role_id = jr.role_id
            JOIN companies c ON jr.company_id = c.company_id
            WHERE a.student_id = ?
            ORDER BY a.application_date DESC, a.application_id DESC
            """,
            (student_id,),
        ).fetchall()
        return rows_to_dicts(rows)


def get_student_interviews(student_id: int, db_path: str | None = None) -> list[dict[str, Any]]:
    """Return all interviews for a student ordered by interview date."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                i.interview_id,
                i.application_id,
                i.interview_date,
                i.interview_round,
                i.interview_status,
                a.application_status,
                c.company_name,
                jr.job_title
            FROM interview_schedule i
            JOIN applications a ON i.application_id = a.application_id
            JOIN job_roles jr ON a.role_id = jr.role_id
            JOIN companies c ON jr.company_id = c.company_id
            WHERE a.student_id = ?
            ORDER BY i.interview_date ASC, i.interview_id ASC
            """,
            (student_id,),
        ).fetchall()
        return rows_to_dicts(rows)


def get_all_interviews(db_path: str | None = None) -> list[dict[str, Any]]:
    """Return all scheduled interviews across all students."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                i.interview_id,
                i.interview_date,
                i.interview_round,
                i.interview_status,
                s.student_id,
                s.student_name,
                c.company_name,
                jr.job_title
            FROM interview_schedule i
            JOIN applications a ON i.application_id = a.application_id
            JOIN students s ON a.student_id = s.student_id
            JOIN job_roles jr ON a.role_id = jr.role_id
            JOIN companies c ON jr.company_id = c.company_id
            ORDER BY i.interview_date ASC, i.interview_id ASC
            """
        ).fetchall()
        return rows_to_dicts(rows)


def get_all_applications(db_path: str | None = None) -> list[dict[str, Any]]:
    """Return all applications across all students."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                a.application_id,
                a.application_date,
                a.application_status,
                s.student_id,
                s.student_name,
                c.company_name,
                jr.job_title
            FROM applications a
            JOIN students s ON a.student_id = s.student_id
            JOIN job_roles jr ON a.role_id = jr.role_id
            JOIN companies c ON jr.company_id = c.company_id
            ORDER BY a.application_id ASC
            """
        ).fetchall()
        return rows_to_dicts(rows)
