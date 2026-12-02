"""Tests for outbound dialling (app/outbound.py) — dry-run only, no real calls."""
import asyncio

import pytest

from app import db
from app.outbound import create_jobs, dial_one, run_outbound_batch


@pytest.mark.asyncio
async def test_dry_run_when_twilio_not_configured(tmp_path):
    """With no Twilio keys, dial_one must return dry_run and never dial."""
    from app import config
    assert not config.TWILIO_CONFIGURED  # tests run with no .env keys
    conn = db.get_connection(str(tmp_path / "test.db"))
    db.init_db(str(tmp_path / "test.db"))
    job_id = db.create_outbound_job(conn, "+919800000001", "cognizant-genc", "2026-12-09")
    job = {"job_id": job_id, "phone": "+919800000001", "drive_id": "cognizant-genc"}
    result_id, status = await dial_one(asyncio.Semaphore(5), conn, job, {})
    assert result_id == job_id
    assert status == "dry_run"
    conn.close()


@pytest.mark.asyncio
async def test_batch_of_five_completes_without_dialling(tmp_path):
    conn = db.get_connection(str(tmp_path / "test.db"))
    db.init_db(str(tmp_path / "test.db"))
    rows = [{"phone": f"+91980000000{i}", "student_roll": f"202400{i}"} for i in range(1, 6)]
    created, skipped = create_jobs(conn, rows, "cognizant-genc", "2026-12-09")
    conn.close()
    assert len(created) == 5 and len(skipped) == 0
    results = await run_outbound_batch(created, {}, db_path=str(tmp_path / "test.db"))
    assert len(results) == 5
    assert all(status == "dry_run" for _, status in results)


def test_retry_count_starts_at_zero(tmp_path):
    conn = db.get_connection(str(tmp_path / "test.db"))
    db.init_db(str(tmp_path / "test.db"))
    job_id = db.create_outbound_job(conn, "+919800000001", "cognizant-genc", "2026-12-09")
    row = conn.execute("SELECT retry_count, status FROM outbound_jobs WHERE job_id = ?",
                       (job_id,)).fetchone()
    assert row["retry_count"] == 0
    assert row["status"] == "pending"
    conn.close()
