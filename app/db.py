"""SQLite traceability store. One row per call, one row per turn, one per job.

Dedup rule (the important one): an outbound job is unique on
(phone, drive_id, call_date). Trying to create the same job twice
raises sqlite3.IntegrityError and the caller must skip it — that is
how "no duplicate calls" is enforced, not just by checking in memory.
"""
import sqlite3
import time
import uuid
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    call_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL,
    phone TEXT,
    student_roll TEXT,
    drive_id TEXT,
    language TEXT,
    outcome TEXT,
    started_at REAL,
    ended_at REAL,
    retry_count INTEGER DEFAULT 0,
    recording_url TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    call_id TEXT NOT NULL,
    turn_no INTEGER NOT NULL,
    user_text TEXT,
    agent_text TEXT,
    language TEXT,
    intent TEXT,
    stt_ms REAL DEFAULT 0,
    dialogue_ms REAL DEFAULT 0,
    tts_ms REAL DEFAULT 0,
    total_ms REAL DEFAULT 0,
    created_at REAL
);
CREATE TABLE IF NOT EXISTS outbound_jobs (
    job_id TEXT PRIMARY KEY,
    phone TEXT NOT NULL,
    drive_id TEXT NOT NULL,
    call_date TEXT NOT NULL,
    student_roll TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    retry_count INTEGER DEFAULT 0,
    error TEXT,
    created_at REAL,
    updated_at REAL,
    UNIQUE(phone, drive_id, call_date)
);
CREATE INDEX IF NOT EXISTS idx_calls_phone ON calls(phone);
CREATE INDEX IF NOT EXISTS idx_calls_outcome ON calls(outcome);
CREATE INDEX IF NOT EXISTS idx_turns_call ON turns(call_id);
"""


def get_connection(db_path=None):
    """Return a connection. check_same_thread=False so FastAPI + asyncio can share it."""
    path = Path(db_path or config.DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    # WAL lets concurrent turns read/write without serialising on every
    # commit as hard as the default rollback journal does. This is what
    # the load test measures: without it, p95 was ~7 s at N=100 purely
    # from SQLite write-lock waiting, not from the dialogue engine.
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=10000")
    # synchronous=NORMAL with WAL: commits no longer fsync on every write.
    # The DB still cannot corrupt; at worst the last transaction is lost
    # on a power cut — acceptable for a call log, and it removes the
    # fsync queue that was dominating p95 under concurrent load.
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def init_db(db_path=None):
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
        # Migration for databases created before recording_url existed:
        # add the column if it is missing (no data loss, idempotent).
        cols = [r[1] for r in conn.execute("PRAGMA table_info(calls)").fetchall()]
        if "recording_url" not in cols:
            conn.execute("ALTER TABLE calls ADD COLUMN recording_url TEXT")
            conn.commit()
    finally:
        conn.close()


def new_call_id(prefix="call"):
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def log_call(conn, call_id, channel="phone", phone=None, student_roll=None,
             drive_id=None, language=None, outcome="in_progress"):
    now = time.time()
    conn.execute(
        "INSERT OR REPLACE INTO calls "
        "(call_id, channel, phone, student_roll, drive_id, language, outcome, started_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (call_id, channel, phone, student_roll, drive_id, language, outcome, now),
    )
    conn.commit()


def update_call(conn, call_id, outcome=None, error=None, retry_count=None, language=None,
                recording_url=None):
    fields, values = [], []
    if outcome is not None:
        fields.append("outcome = ?"); values.append(outcome)
    if error is not None:
        fields.append("error = ?"); values.append(error)
    if retry_count is not None:
        fields.append("retry_count = ?"); values.append(retry_count)
    if language is not None:
        fields.append("language = ?"); values.append(language)
    if recording_url is not None:
        fields.append("recording_url = ?"); values.append(recording_url)
    if outcome in ("completed", "failed", "no_answer", "callback_requested"):
        fields.append("ended_at = ?"); values.append(time.time())
    if not fields:
        return
    values.append(call_id)
    conn.execute(f"UPDATE calls SET {', '.join(fields)} WHERE call_id = ?", values)
    conn.commit()


def log_turn(conn, call_id, turn_no, user_text, agent_text, language, intent,
             stt_ms=0.0, dialogue_ms=0.0, tts_ms=0.0, total_ms=0.0):
    conn.execute(
        "INSERT INTO turns (call_id, turn_no, user_text, agent_text, language, intent,"
        " stt_ms, dialogue_ms, tts_ms, total_ms, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (call_id, turn_no, user_text, agent_text, language, intent,
         stt_ms, dialogue_ms, tts_ms, total_ms, time.time()),
    )
    conn.commit()


def create_outbound_job(conn, phone, drive_id, call_date, student_roll=None):
    """Insert a job. Raises sqlite3.IntegrityError on duplicate (phone, drive, date).

    The phone is normalised to digits first: a trigger typed as
    "+91<8439901451>" (angle brackets left in from the command
    template, real parallel calls 3 Dec 2026) must not be stored with
    the brackets — the raw form broke the outbound-job lookup and the
    dedup. 10 digits become +91…, 12 digits starting with 91 become
    +…, anything else is stored as given.
    """
    job_id = f"job_{uuid.uuid4().hex[:12]}"
    now = time.time()
    digits = "".join(c for c in str(phone or "") if c.isdigit())
    if len(digits) == 10:
        phone = f"+91{digits}"
    elif len(digits) == 12 and digits.startswith("91"):
        phone = f"+{digits}"
    conn.execute(
        "INSERT INTO outbound_jobs "
        "(job_id, phone, drive_id, call_date, student_roll, status, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)",
        (job_id, phone, drive_id, call_date, student_roll, now, now),
    )
    conn.commit()
    return job_id


def update_job(conn, job_id, status=None, retry_count=None, error=None):
    fields, values = [], []
    if status is not None:
        fields.append("status = ?"); values.append(status)
    if retry_count is not None:
        fields.append("retry_count = ?"); values.append(retry_count)
    if error is not None:
        fields.append("error = ?"); values.append(error)
    fields.append("updated_at = ?"); values.append(time.time())
    values.append(job_id)
    conn.execute(f"UPDATE outbound_jobs SET {', '.join(fields)} WHERE job_id = ?", values)
    conn.commit()


def get_job(conn, job_id):
    row = conn.execute("SELECT * FROM outbound_jobs WHERE job_id = ?", (job_id,)).fetchone()
    return dict(row) if row else None


def get_call(conn, call_id):
    row = conn.execute("SELECT * FROM calls WHERE call_id = ?", (call_id,)).fetchone()
    if row is None:
        return None
    turns = conn.execute(
        "SELECT * FROM turns WHERE call_id = ? ORDER BY turn_no", (call_id,)).fetchall()
    call = dict(row)
    call["turns"] = [dict(t) for t in turns]
    return call


def list_calls(conn, outcome=None, phone=None, limit=50):
    sql = "SELECT * FROM calls"
    clauses, values = [], []
    if outcome:
        clauses.append("outcome = ?"); values.append(outcome)
    if phone:
        clauses.append("phone = ?"); values.append(phone)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY started_at DESC LIMIT ?"
    values.append(limit)
    return [dict(r) for r in conn.execute(sql, values).fetchall()]


def search_calls(conn, query, limit=50):
    like = f"%{query}%"
    rows = conn.execute(
        "SELECT * FROM calls WHERE call_id LIKE ? OR phone LIKE ? OR outcome LIKE ?"
        " OR student_roll LIKE ? ORDER BY started_at DESC LIMIT ?",
        (like, like, like, like, limit),
    ).fetchall()
    return [dict(r) for r in rows]
