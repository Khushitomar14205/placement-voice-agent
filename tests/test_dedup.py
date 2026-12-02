"""Tests for no-duplicate-calls: UNIQUE(phone, drive_id, call_date)."""
import sqlite3

import pytest

from app import db


def test_second_job_same_phone_drive_date_is_blocked(tmp_path):
    conn = db.get_connection(str(tmp_path / "test.db"))
    db.init_db(str(tmp_path / "test.db"))
    db.create_outbound_job(conn, "+919800000001", "cognizant-genc", "2026-12-09", "2024001")
    with pytest.raises(sqlite3.IntegrityError):
        db.create_outbound_job(conn, "+919800000001", "cognizant-genc", "2026-12-09", "2024001")
    conn.close()


def test_same_phone_different_drive_is_allowed(tmp_path):
    conn = db.get_connection(str(tmp_path / "test.db"))
    db.init_db(str(tmp_path / "test.db"))
    db.create_outbound_job(conn, "+919800000001", "cognizant-genc", "2026-12-09")
    # Different drive: a new job is fine.
    job_id = db.create_outbound_job(conn, "+919800000001", "tcs-nqt", "2026-12-12")
    assert job_id.startswith("job_")
    conn.close()


def test_create_jobs_skips_duplicates(tmp_path):
    from app.outbound import create_jobs
    conn = db.get_connection(str(tmp_path / "test.db"))
    db.init_db(str(tmp_path / "test.db"))
    rows = [{"phone": "+919800000001", "student_roll": "2024001"},
            {"phone": "+919800000001", "student_roll": "2024001"}]
    created, skipped = create_jobs(conn, rows, "cognizant-genc", "2026-12-09")
    assert len(created) == 1
    assert len(skipped) == 1
    conn.close()
