"""Parallel outbound dialling, with a concurrency limit and no duplicates.

- asyncio.Semaphore(5): at most 5 calls are dialled at once (task spec).
- Dedup: a job is created in SQLite first (UNIQUE phone+drive+date).
  If it already exists, we skip it — no second call, ever.
- Retries: max 2 retries, only on a failed dial (not on no-answer
  after the call connected — that is logged, not retried blindly).
- Dry-run: with no Twilio keys, jobs are logged as 'dry_run' and
  NOTHING is dialled. The trigger endpoint must never crash without keys.
"""
import asyncio
import sqlite3
import time

from . import config, db

MAX_RETRIES = 2
RETRY_BACKOFF_S = [5, 15]  # wait 5s, then 15s before retrying


async def dial_one(semaphore, conn, job, students_by_phone):
    """Dial one job. Returns (job_id, status). Never raises."""
    async with semaphore:
        job_id = job["job_id"]
        # Retry loop for the dial itself.
        for attempt in range(MAX_RETRIES + 1):
            try:
                if not config.TWILIO_CONFIGURED:
                    db.update_job(conn, job_id, status="dry_run")
                    return job_id, "dry_run"
                from twilio.rest import Client
                client = Client(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)
                student = students_by_phone.get(job["phone"])
                name = student["name"] if student else "student"
                # Twilio calls our /voice/outbound webhook; the greeting there
                # is personalised from the same job record.
                call = client.calls.create(
                    to=job["phone"],
                    from_=config.TWILIO_PHONE_NUMBER,
                    url=f"{config.PUBLIC_BASE_URL}/voice/outbound?call_id={job_id}",
                    status_callback=f"{config.PUBLIC_BASE_URL}/voice/status",
                    status_callback_event=["completed", "failed", "no-answer", "busy"],
                    timeout=30,
                    # record=True: Twilio records the call audio.
                    # Consent-only: testers agree to recording before the
                    # call (see docs/DEMO_SCRIPT.md). The recording URL
                    # arrives in the /voice/status callback and is stored
                    # on the call record (calls.recording_url).
                    record=True,
                )
                db.update_job(conn, job_id, status="dialled")
                db.log_call(conn, call.sid, channel="phone", phone=job["phone"],
                            student_roll=job.get("student_roll"),
                            drive_id=job["drive_id"], outcome="in_progress")
                return job_id, "dialled"
            except Exception as exc:  # noqa: BLE001 — log it, retry, never crash the batch
                if attempt < MAX_RETRIES:
                    db.update_job(conn, job_id, status="retrying", retry_count=attempt + 1)
                    await asyncio.sleep(RETRY_BACKOFF_S[attempt])
                    continue
                db.update_job(conn, job_id, status="failed", retry_count=attempt,
                              error=str(exc)[:500])
                return job_id, "failed"
        return job_id, "failed"


async def run_outbound_batch(jobs, students_by_phone, db_path=None):
    """Dial a list of job dicts in parallel (max OUTBOUND_CONCURRENCY)."""
    conn = db.get_connection(db_path)
    try:
        semaphore = asyncio.Semaphore(config.OUTBOUND_CONCURRENCY)
        results = await asyncio.gather(
            *(dial_one(semaphore, conn, job, students_by_phone) for job in jobs)
        )
        return results
    finally:
        conn.close()


def create_jobs(conn, rows, drive_id, call_date):
    """Create jobs for CSV rows. Returns (created_jobs, skipped_duplicates).

    Each row needs a phone. Dedup is enforced by the UNIQUE constraint
    in SQLite — a duplicate raises IntegrityError and is counted, not dialled.
    """
    created, skipped = [], []
    for row in rows:
        phone = (row.get("phone") or "").strip()
        if not phone:
            continue
        try:
            job_id = db.create_outbound_job(
                conn, phone, drive_id, call_date,
                student_roll=(row.get("student_roll") or row.get("roll_no") or "").strip() or None,
            )
            created.append({"job_id": job_id, "phone": phone, "drive_id": drive_id,
                            "call_date": call_date,
                            "student_roll": (row.get("student_roll") or row.get("roll_no") or "").strip() or None})
        except sqlite3.IntegrityError:
            skipped.append({"phone": phone, "drive_id": drive_id, "call_date": call_date,
                            "reason": "duplicate: same phone + drive + date already exists"})
    return created, skipped
