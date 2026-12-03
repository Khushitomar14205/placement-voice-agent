"""Tests for the Exotel adapter (app/exotel.py). Dry-run only, no real calls.

Exotel returns ExoML (TwiML-like XML) and its <Gather> is DTMF-only,
so these tests drive the keypad flow: language -> roll -> branch -> menu.
The dialogue itself is the shared app/dialogue.py engine — a DTMF "1"
for eligibility must run the exact same code as the spoken question.
"""
import asyncio

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app import config, db
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "test.db"))
    db.init_db(str(tmp_path / "test.db"))
    from app import exotel
    from app.twilio_app import STATES as TWILIO_STATES
    from app.twilio_app import app
    # Force the <Say> text path: stub Sarvam TTS to "unavailable" so the
    # prompt words stay in the XML where these tests can assert on them.
    # The tests must stay offline and deterministic; the real-audio <Play>
    # path is verified separately (voicebot tests + real calls). Without
    # this stub, a connected Sarvam key makes _speak_xml return a <Play>
    # URL instead of <Say> text and these assertions fail.
    monkeypatch.setattr(exotel, "sarvam_tts", lambda *a, **k: (None, True))
    exotel.STATES.clear()
    exotel.PENDING.clear()
    TWILIO_STATES.clear()
    with TestClient(app) as c:
        yield c
    exotel.STATES.clear()
    exotel.PENDING.clear()


def test_exotel_inbound_returns_exoml_greeting(client, monkeypatch):
    """POST /exotel/inbound -> valid ExoML with a greeting + DTMF Gather."""
    from app import exotel
    monkeypatch.setattr(exotel, "load_test_mapping", lambda path=None: {})
    resp = client.post("/exotel/inbound",
                       data={"CallSid": "exo-greet-1", "CallFrom": "+919999999999"})
    assert resp.status_code == 200
    assert "application/xml" in resp.headers["content-type"]
    assert "<Response>" in resp.text
    assert "<Gather" in resp.text
    assert "Press 1 for English" in resp.text


def test_exotel_inbound_with_mapping_resolves_caller(client, monkeypatch):
    """A mapped phone resolves to its mock student and skips verification."""
    from app import exotel
    monkeypatch.setattr(exotel, "load_test_mapping",
                        lambda path=None: {"9999999999": "S001"})
    resp = client.post("/exotel/inbound",
                       data={"CallSid": "exo-map-1", "CallFrom": "+919999999999"})
    assert resp.status_code == 200
    assert "Aarav Sharma" in resp.text
    assert "Press 1 for eligibility" in resp.text


def test_exotel_inbound_without_mapping_falls_back_to_verification(client, monkeypatch):
    """No mapping file -> generic prompt: language, then roll + branch."""
    from app import exotel
    monkeypatch.setattr(exotel, "load_test_mapping", lambda path=None: {})
    resp = client.post("/exotel/inbound",
                       data={"CallSid": "exo-nomap-1", "CallFrom": "+919999999999"})
    assert resp.status_code == 200
    assert "Aarav Sharma" not in resp.text
    assert "Press 1 for English" in resp.text


def test_exotel_dtmf_flow_verified_and_eligibility(client, monkeypatch):
    """Full keypad journey: language 1 -> roll -> branch 1 -> menu 1 (eligibility).

    Runs the shared dialogue engine: the DTMF answer must be the same
    eligibility answer the spoken question gets on Twilio.
    """
    from app import exotel
    monkeypatch.setattr(exotel, "load_test_mapping", lambda path=None: {})
    call_id = "exo-dtmf-1"
    resp = client.post("/exotel/inbound",
                       data={"CallSid": call_id, "CallFrom": "+919999999999"})
    assert resp.status_code == 200
    # 1 = English
    resp = client.post(f"/exotel/turn?call_id={call_id}", data={"DigitsPressed": "1"})
    assert "roll number" in resp.text.lower()
    assert 'numDigits="7"' in resp.text
    # 7-digit roll number -> branch choice (1 = CSE-AI&ML)
    resp = client.post(f"/exotel/turn?call_id={call_id}",
                       data={"DigitsPressed": "2024001"})
    assert "CSE AI ML" in resp.text
    assert 'numDigits="1"' in resp.text
    # 1 = CSE-AI&ML -> verified, menu shown
    resp = client.post(f"/exotel/turn?call_id={call_id}", data={"DigitsPressed": "1"})
    assert "Aarav Sharma" in resp.text
    assert "Press 1 for eligibility" in resp.text
    # Menu 1 = eligibility (same engine as the spoken question)
    resp = client.post(f"/exotel/turn?call_id={call_id}", data={"DigitsPressed": "1"})
    assert "eligible" in resp.text.lower()
    assert "not eligible" not in resp.text.lower()


def test_exotel_decline_marks_job_declined_and_is_not_redialled(client, tmp_path):
    """'I won't attend' -> intent declined, job marked declined, batch
    refuses to dial it again (even with a fake HTTP client that would
    raise if called)."""
    from app import config, db, exotel
    conn = db.get_connection(str(tmp_path / "test.db"))
    job_id = db.create_outbound_job(conn, "+919800000001", "cognizant-genc",
                                    "2026-12-09", student_roll="2024001")
    conn.close()
    # Outbound-answered call: CustomField carries the job id.
    resp = client.post("/exotel/inbound",
                       data={"CallSid": "exo-sid-1", "CustomField": job_id,
                             "CallFrom": "+919800000001"})
    assert "Aarav Sharma" in resp.text
    resp = client.post("/exotel/turn", json={"call_id": job_id, "text": "I won't attend"})
    assert "will not call you again" in resp.text
    conn = db.get_connection(str(tmp_path / "test.db"))
    row = conn.execute("SELECT status FROM outbound_jobs WHERE job_id = ?",
                       (job_id,)).fetchone()
    assert row["status"] == "declined"
    conn.close()

    def _must_not_be_called(*args, **kwargs):
        raise AssertionError("declined job must never be dialled")

    job = {"job_id": job_id, "phone": "+919800000001",
           "drive_id": "cognizant-genc"}
    results = asyncio.run(exotel.run_exotel_batch(
        [job], {}, db_path=str(tmp_path / "test.db"), http_post=_must_not_be_called))
    assert results == [(job_id, "declined")]


def test_exotel_dedup_blocks_second_job_same_phone_drive_date(client):
    """Same phone + drive + date twice -> second trigger is skipped."""
    body = {"phone": "+919800000001", "drive_id": "cognizant-genc"}
    first = client.post("/exotel/outbound", json=body)
    assert first.status_code == 200
    assert first.json()["created"] == 1
    assert first.json()["dry_run"] is True
    second = client.post("/exotel/outbound", json=body)
    assert second.json()["created"] == 0
    assert second.json()["skipped_duplicates"] == 1


def test_exotel_outbound_dry_run_without_keys(client, monkeypatch):
    """No Exotel keys -> dry_run, job logged, and httpx.post is never called."""
    from app import config
    assert not config.EXOTEL_CONFIGURED  # tests run with no .env keys

    def _must_not_be_called(*args, **kwargs):
        raise AssertionError("dry run must never dial")

    monkeypatch.setattr("httpx.post", _must_not_be_called)
    resp = client.post("/exotel/outbound",
                       json={"phone": "+919800000002", "drive_id": "cognizant-genc"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["provider"] == "exotel"
    assert data["dry_run"] is True
    assert data["jobs"][0]["status"] == "dry_run"


def test_exotel_status_callback_updates_call_and_recording(client):
    """Status callback stores outcome + recording URL on the call record."""
    resp = client.post("/exotel/inbound",
                       data={"CallSid": "exo-status-1", "CallFrom": "+919999999999"})
    assert resp.status_code == 200
    resp = client.post("/exotel/status",
                       data={"CallSid": "exo-status-1", "CallStatus": "completed",
                             "RecordingUrl": "https://example.com/rec.mp3"})
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    call = client.get("/calls/exo-status-1")
    assert call.status_code == 200
    assert call.json()["outcome"] == "completed"
    assert call.json()["recording_url"] == "https://example.com/rec.mp3"


def test_should_retry_dial_never_retries_a_decline():
    from app.exotel import should_retry_dial
    assert should_retry_dial("declined", "completed") is False
    assert should_retry_dial("failed", "declined") is False
    assert should_retry_dial("failed", "completed") is True
    assert should_retry_dial("completed", "completed") is False


def test_exotel_outbound_request_shape_and_400_body(tmp_path, monkeypatch):
    """Outbound dial: From has no '+', no localhost StatusCallback, and
    a 400's response body is kept in the job error (it names the bad
    field). Regression: api.exotel.com returned 400 on 3 Dec 2026
    because From carried '+' and StatusCallback was localhost."""
    import asyncio
    from app import config, db, exotel

    db_path = str(tmp_path / "test400.db")
    db.init_db(db_path)
    monkeypatch.setattr(config, "EXOTEL_SID", "test-sid")
    monkeypatch.setattr(config, "EXOTEL_API_KEY", "test-key")
    monkeypatch.setattr(config, "EXOTEL_API_TOKEN", "test-token")
    monkeypatch.setattr(config, "EXOTEL_EXOPHONE", "08040270112")
    monkeypatch.setattr(config, "EXOTEL_CONFIGURED", True)
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "http://localhost:8000")
    monkeypatch.setattr(exotel, "RETRY_BACKOFF_S", [0, 0])

    seen = {}

    class FakeResp:
        status_code = 400
        text = "Invalid From number"

    def _fake_post(url, auth=None, data=None, timeout=None):
        seen["url"] = url
        seen["auth"] = auth
        seen["data"] = data
        return FakeResp()

    conn = db.get_connection(db_path)
    job_id = db.create_outbound_job(conn, "+918439901451", "cognizant-genc",
                                    "2026-12-09", student_roll="2024002")
    conn.close()
    job = {"job_id": job_id, "phone": "+918439901451",
           "drive_id": "cognizant-genc"}
    results = asyncio.run(exotel.run_exotel_batch(
        [job], {}, db_path=db_path, http_post=_fake_post))
    assert results == [(job_id, "failed")]
    assert seen["url"] == "https://api.in.exotel.com/v1/Accounts/test-sid/Calls/connect"
    assert seen["auth"] == ("test-key", "test-token")
    assert seen["data"]["From"] == "08439901451"  # 0 + 10 digits, not E.164
    assert seen["data"]["CallerId"] == "08040270112"
    assert "StatusCallback" not in seen["data"]  # localhost is unreachable
    conn = db.get_connection(db_path)
    row = conn.execute("SELECT status, error FROM outbound_jobs WHERE job_id = ?",
                       (job_id,)).fetchone()
    conn.close()
    assert row["status"] == "failed"
    assert "400" in row["error"] and "Invalid From number" in row["error"]
