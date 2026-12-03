"""Exotel adapter. Same dialogue engine, same SQLite log — different phone line.

Why Exotel exists at all: the Twilio trial console's Buy-a-number page
errors ("The Card pattern may only be used within a Page or Modal
pattern"), so no Twilio number could be claimed. The Exotel trial
assigns a trial ExoPhone automatically, so Exotel is the live telephony
path and Twilio stays as primary/fallback in the code.

How Exotel differs from Twilio (read the docs, don't guess):
- Inbound: Exotel POSTs call details to our webhook and we return
  ExoML XML — the same verbs as TwiML (<Response>, <Say>, <Gather>,
  <Play>, <Hangup/>). Source: Exotel "Programmable Voice" docs,
  developer.exotel.com/docs/exoml/programmable-voice.
- BUT ExoML <Gather> is DTMF-only: <Gather numDigits="1"
  action="/voice/menu" timeout="5">. It does NOT do speech
  recognition the way Twilio's <Gather input="speech"> does. So the
  Exotel path is keypad-driven: 1 press per answer. The DTMF digits
  are translated to the same plain-text sentences handle_turn()
  understands, so app/dialogue.py stays the single dialogue truth —
  nothing is duplicated, and a DTMF "1" for eligibility runs the exact
  same eligibility code as the spoken question does on Twilio.
- Outbound: POST https://api.in.exotel.com/v1/Accounts/{SID}/Calls/connect
  (India host; api.exotel.com is Singapore), HTTP Basic Auth with the
  API Key as username and API Token as password. Form fields: From
  (number to call), CallerId (your ExoPhone), Url (the Exotel Flow URL
  that controls the call), CallType=trans, Record=true,
  StatusCallback, CustomField (we put our job_id here so callbacks can
  be matched back to the job). Source: Exotel "Connect Voice AI with
  Flow API" / Voice v1 docs. Record=true is the documented recording
  switch: "Set to true to record the call. Default: false."
  (developer.exotel.com/docs/call-support/call-features/call-recording).
  Recording is consent-only — see docs/DEMO_SCRIPT.md.
- The flow chain: API call (Url = flow URL) -> Exotel Flow
  'mietstudent1 Landing Flow' -> its Passthru applet POSTs to
  PUBLIC_BASE_URL/exotel/inbound -> we return ExoML -> Exotel
  executes it. So the Flow URL in the API call is NOT our server;
  our server is the Passthru target inside the flow (see README).
- Trial rules: outbound only to verified users (co-workers); inbound
  callers from unverified numbers are prompted for the account PIN
  before the flow runs. Call recording is available on trial calls.

DTMF menu (after verification):
  1 eligibility | 2 date | 3 venue | 4 CTC | 5 rounds | 6 documents
  0 callback    | 9 goodbye
Branch digits: 1 CSE-AI&ML | 2 CSE | 3 IT | 4 ECE. Language: 1 English, 2 Hindi.
"""
import json
import time
import xml.sax.saxutils as sax

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from . import config, db
from .data_loader import find_drive, find_student_by_phone, load_drives, load_faq, load_students
from .dialogue import CallState, handle_turn, reply
from .outbound import MAX_RETRIES, RETRY_BACKOFF_S, create_jobs
from .speech import sarvam_tts

router = APIRouter()

STUDENTS = load_students()
DRIVES = load_drives()
FAQ = load_faq()
STATES = {}       # call_id -> CallState (memory within one call only)
PENDING = {}      # call_id -> {"stage": ..., "roll": ...} (DTMF progress)

BRANCH_DIGITS = {"1": "CSE-AI&ML", "2": "CSE", "3": "IT", "4": "ECE"}
MENU_DIGITS = {
    "1": "Am I eligible?",
    "2": "When is the drive?",
    "3": "Where is the drive?",
    "4": "What is the CTC?",
    "5": "What are the rounds?",
    "6": "What documents should I bring?",
    "7": "yes",  # answer to the attendance question
    "8": "no",   # answer to the attendance question
    "0": "callback",
    "9": "goodbye",
}
MENU_PROMPT = {
    "en": ("Press 1 for eligibility, 2 for date, 3 for venue, 4 for CTC, "
           "5 for rounds, 6 for documents, 0 for a callback, 9 to end the call."),
    "hi": ("Eligibility ke liye 1, date ke liye 2, venue ke liye 3, CTC ke liye 4, "
           "rounds ke liye 5, documents ke liye 6, callback ke liye 0, "
           "call khatm karne ke liye 9 dabayein."),
}


def _state(call_id, drive_id=None, language="en"):
    if call_id not in STATES:
        STATES[call_id] = CallState(call_id, drive_id=drive_id, language=language)
    return STATES[call_id]


def _digits(phone):
    """Last 10 digits — how we compare phone numbers, ignoring +91 / 0."""
    return "".join(c for c in str(phone or "") if c.isdigit())[-10:]


# ------------------------------------------------------- test mapping ---
def load_test_mapping(path=None):
    """Local-only mapping: real verified phone -> mock student_id.

    File: data/test_mapping.json (git-ignored, never committed).
    Format: {"+91XXXXXXXXXX": "S001", ...} — phones are matched on their
    last 10 digits. Returns {} when the file is absent: the agent then
    falls back to the generic verification prompt (ask roll + branch).
    See data/test_mapping.example.json for the shape.
    """
    from pathlib import Path
    p = Path(path) if path else config.DATA_DIR / "test_mapping.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def resolve_test_caller(phone, students, mapping=None):
    """A verified tester's real phone -> their mock student record.

    Returns None when the phone is not in the mapping: the caller is
    then asked for roll + branch like any other caller. Real numbers
    never enter students.csv — the mapping file is local-only.
    """
    mapping = mapping if mapping is not None else load_test_mapping()
    wanted = _digits(phone)
    if not wanted:
        return None
    for raw_phone, student_id in mapping.items():
        if _digits(raw_phone) == wanted:
            for s in students:
                if str(s.get("student_id", "")).strip() == str(student_id).strip():
                    return s
    return None


def _exotel_from_number(phone):
    """Format a phone number the way Exotel's flow-connect API wants it.

    Exotel's doc for this endpoint: for mobile numbers, prefix the 10
    digits with a 0 (e.g. 09052161119). E.164 (+91...) and bare
    country-code (91...) forms both return 400 'Bad or missing
    parameters' (code 34001) — seen on real calls, 3 Dec 2026. The
    newer Voice AI docs say E.164, but this cluster enforces the
    0-prefixed form.
    """
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 10:
        return "0" + digits
    return digits


def flow_url():
    """The Exotel Flow URL used as `Url` in outbound API calls.

    Copy the exact value from App Bazaar -> flow -> Flow settings into
    EXOTEL_FLOW_URL if it differs; otherwise build it in the documented
    shape http://my.exotel.com/{sid}/exoml/start_voice/{app_id}.
    """
    if config.EXOTEL_FLOW_URL:
        return config.EXOTEL_FLOW_URL
    # http (not https): every Exotel doc example shows the flow URL as
    # http://my.exotel.com/... — the https form was still 400 (34001)
    # on 3 Dec 2026 with everything else fixed.
    return f"http://my.exotel.com/{config.EXOTEL_SID}/exoml/start_voice/{config.EXOTEL_APP_ID}"


# ------------------------------------------------------- ExoML helpers ---
def _exoml(inner):
    return Response(
        content=f'<?xml version="1.0" encoding="UTF-8"?><Response>{inner}</Response>',
        media_type="application/xml")


def _speak_xml(call_id, state, text, suffix=""):
    """Play Sarvam TTS mp3 if we have one, else Exotel <Say> (same text).

    Same rule as Twilio: a call never goes silent. Sarvam has a 2 s
    timeout inside sarvam_tts; on failure we fall back to <Say>.
    `suffix` keeps two audio files in one turn from overwriting each
    other (reply + menu prompt share a turn number).
    """
    start = time.time()
    audio, _fallback = sarvam_tts(text, state.language)
    if audio is None:
        safe = sax.escape(text)
        return f"<Say>{safe}</Say>", (time.time() - start) * 1000
    fname = f"{call_id}_{state.turn_no}{suffix}.mp3"
    (config.AUDIO_DIR / fname).write_bytes(audio)
    url = f"{config.PUBLIC_BASE_URL}/static/audio/{fname}"
    return f"<Play>{sax.escape(url)}</Play>", (time.time() - start) * 1000


def _gather(say_text, action, num_digits, language="en", call_id=None, state=None):
    """One DTMF turn: speak, then listen for `num_digits` key presses.

    ExoML <Gather> is DTMF-only (no speech input). After the Gather,
    a <Say> + <Hangup/> covers the no-input case: if the caller presses
    nothing, Exotel falls through to those verbs instead of silence.
    """
    if call_id is not None and state is not None:
        spoken, _ms = _speak_xml(call_id, state, say_text)
    else:
        spoken = f"<Say>{sax.escape(say_text)}</Say>"
    return (f'<Gather numDigits="{num_digits}" action="{sax.escape(action)}" '
            f'timeout="8" method="POST">{spoken}</Gather>'
            f"<Say>I did not hear anything. Please call back, or press 0 for a "
            f"callback from the placement office.</Say><Hangup/>")


def _menu_gather(call_id, state, spoken_text):
    """Speak a reply, then present the DTMF menu again."""
    spoken, _ms = _speak_xml(call_id, state, spoken_text)
    menu = MENU_PROMPT["hi" if state.language == "hi" else "en"]
    menu_spoken, _ms2 = _speak_xml(call_id, state, menu, suffix="_menu")
    return _exoml(
        f'<Gather numDigits="1" action="{sax.escape(f"/exotel/turn?call_id={call_id}")}" '
        f'timeout="8" method="POST">{spoken}{menu_spoken}</Gather>'
        f"<Say>I did not hear anything. Please call back, or press 0 for a "
        f"callback from the placement office.</Say><Hangup/>")


# ------------------------------------------------------- shared turn ---
def _do_turn(call_id, user_text):
    """One text turn through the shared dialogue engine. Returns
    (agent_text, intent, language, state). Logs the turn to SQLite and
    closes the call record on goodbye / callback / decline.

    A decline also marks the outbound job 'declined' (when call_id is a
    job id) so the batch never re-dials that student about this drive.
    """
    state = _state(call_id)
    conn = db.get_connection()
    try:
        start = time.time()
        t0 = time.time()
        agent_text, intent, lang = handle_turn(state, user_text, STUDENTS, DRIVES, FAQ)
        dialogue_ms = (time.time() - t0) * 1000
        total_ms = (time.time() - start) * 1000
        db.log_turn(conn, call_id, state.turn_no, user_text, agent_text, lang, intent,
                    dialogue_ms=dialogue_ms, total_ms=total_ms)
        if intent == "goodbye":
            db.update_call(conn, call_id, outcome="completed")
        elif state.callback_requested:
            db.update_call(conn, call_id, outcome="callback_requested")
        elif intent == "declined":
            db.update_call(conn, call_id, outcome="declined")
            db.update_job(conn, call_id, status="declined")
        return agent_text, intent, lang, state
    finally:
        conn.close()


def _personal_greeting(state, student, drive):
    """Outbound-style greeting for a caller we already know. It states
    the drive and asks if they will attend — it never claims eligibility
    upfront (eligibility is answered only if they ask)."""
    if state.language == "hi":
        return (f"Namaste {student['name']}, main MIET placement office se bol rahi hoon. "
                f"{drive['company']} ka drive {drive['date']} ko hai, {drive['venue']} mein, "
                f"{drive['slot_time']}. Kya aap attend karenge?")
    return (f"Hello {student['name']}, this is the MIET placement office. "
            f"The {drive['company']} drive is on {drive['date']}, {drive['venue']}, "
            f"{drive['slot_time']}. Will you be attending?")


# ------------------------------------------------------- webhooks ---
async def _read_form_or_json(request):
    """Exotel posts form fields; accept JSON too (tests + Passthru)."""
    data = {}
    try:
        form = await request.form()
        data.update({k: str(v) for k, v in form.items()})
    except Exception:
        pass
    try:
        body = await request.json()
        if isinstance(body, dict):
            data.update({k: str(v) for k, v in body.items()})
    except Exception:
        pass
    data.update({k: str(v) for k, v in request.query_params.items()})
    return data


@router.post("/exotel/inbound")
async def exotel_inbound(request: Request):
    """Exotel calls this (via the flow's Passthru applet) when someone
    dials the ExoPhone, and when an outbound call is answered.

    Exotel fields: CallSid, CallFrom (caller), CallTo, CustomField
    (our job_id on outbound calls). We resolve the caller in order:
    job -> test mapping -> nobody known (generic verification prompt).
    """
    data = await _read_form_or_json(request)
    call_id = (data.get("call_id") or data.get("CustomField")
               or data.get("CallSid") or db.new_call_id("exo"))
    phone = data.get("CallFrom") or data.get("From") or ""
    conn = db.get_connection()
    try:
        db.log_call(conn, call_id, channel="exotel", phone=phone, outcome="in_progress")
    finally:
        conn.close()

    student = None
    job = None
    if call_id.startswith("job_"):
        conn = db.get_connection()
        try:
            job = db.get_job(conn, call_id)
        finally:
            conn.close()
        if job:
            student = find_student_by_phone(STUDENTS, job["phone"])
            if not student and job.get("student_roll"):
                for s in STUDENTS:
                    if str(s["roll_no"]).strip() == str(job["student_roll"]).strip():
                        student = s
    if student is None:
        student = resolve_test_caller(phone, STUDENTS)

    drive = DRIVES[0]
    if student is not None:
        # Known caller: pre-verified, straight to the menu.
        state = _state(call_id, drive_id=drive["drive_id"],
                       language=student.get("language_pref") or "en")
        state.verified = True
        state.student = student
        PENDING[call_id] = {"stage": "menu", "roll": None}
        return _menu_gather(call_id, state, _personal_greeting(state, student, drive))

    # Unknown caller: language choice first, then roll + branch (DTMF).
    state = _state(call_id, drive_id=drive["drive_id"])
    PENDING[call_id] = {"stage": "language", "roll": None}
    prompt = ("Namaste, MIET placement drive assistant. Press 1 for English. "
              "Hindi ke liye 2 dabayein.")
    return _exoml(_gather(prompt, f"/exotel/turn?call_id={call_id}", 1, "en"))


@router.post("/exotel/turn")
async def exotel_turn(request: Request):
    """Next turn. Accepts DigitsPressed (DTMF), SpeechResult, or JSON text."""
    data = await _read_form_or_json(request)
    call_id = data.get("call_id") or data.get("CallSid") or db.new_call_id("exo")
    state = _state(call_id)
    pending = PENDING.setdefault(call_id, {"stage": "language", "roll": None})

    text = data.get("SpeechResult") or data.get("text") or ""
    if text:
        agent_text, intent, lang, state = _do_turn(call_id, text)
        if intent in ("goodbye", "callback", "declined"):
            spoken, _ms = _speak_xml(call_id, state, agent_text)
            return _exoml(f"{spoken}<Hangup/>")
        return _menu_gather(call_id, state, agent_text)

    digits = (data.get("DigitsPressed") or data.get("digits") or "").strip()
    if not digits:
        # No key pressed: silence path — say so plainly, then hang up
        # (logged as a silence turn, like the Twilio path).
        agent_text, intent, lang, state = _do_turn(call_id, "")
        spoken, _ms = _speak_xml(call_id, state, agent_text)
        return _exoml(f"{spoken}<Hangup/>")

    stage = pending["stage"]
    if stage == "language":
        if digits == "2":
            state.language = "hi"
        else:
            state.language = "en"
        pending["stage"] = "roll"
        prompt = ("Please enter your 7 digit roll number, then press hash."
                  if state.language == "en" else
                  "Kripya apna 7 ank ka roll number dabayein.")
        return _exoml(_gather(prompt, f"/exotel/turn?call_id={call_id}", 7,
                              state.language, call_id, state))
    if stage == "roll":
        if len(digits) != 7 or not digits.isdigit():
            prompt = ("That was not a 7 digit roll number. Please try again."
                      if state.language == "en" else
                      "Yeh 7 ank ka roll number nahi tha. Kripya dobara try karein.")
            return _exoml(_gather(prompt, f"/exotel/turn?call_id={call_id}", 7,
                                  state.language, call_id, state))
        pending["roll"] = digits
        pending["stage"] = "branch"
        prompt = ("Press 1 for CSE AI ML, 2 for CSE, 3 for IT, 4 for ECE."
                  if state.language == "en" else
                  "CSE AI ML ke liye 1, CSE ke liye 2, IT ke liye 3, ECE ke liye 4 dabayein.")
        return _exoml(_gather(prompt, f"/exotel/turn?call_id={call_id}", 1,
                              state.language, call_id, state))
    if stage == "branch":
        branch = BRANCH_DIGITS.get(digits)
        if branch is None:
            prompt = ("Please press 1, 2, 3 or 4 for your branch."
                      if state.language == "en" else
                      "Kripya apni branch ke liye 1, 2, 3 ya 4 dabayein.")
            return _exoml(_gather(prompt, f"/exotel/turn?call_id={call_id}", 1,
                                  state.language, call_id, state))
        roll = pending.get("roll") or ""
        pending["stage"] = "menu"
        agent_text, intent, lang, state = _do_turn(
            call_id, f"roll {roll} branch {branch}")
        if intent == "verify_fail":
            pending["stage"] = "roll"
            prompt = f"{agent_text} Please enter your 7 digit roll number again."
            return _exoml(_gather(prompt, f"/exotel/turn?call_id={call_id}", 7,
                                  state.language, call_id, state))
        return _menu_gather(call_id, state, agent_text)

    # stage == "menu": one digit = one question, via the shared engine.
    question = MENU_DIGITS.get(digits)
    if question is None:
        return _menu_gather(call_id, state, reply("fallback", state.language))
    agent_text, intent, lang, state = _do_turn(call_id, question)
    if intent in ("goodbye", "callback", "declined"):
        spoken, _ms = _speak_xml(call_id, state, agent_text)
        return _exoml(f"{spoken}<Hangup/>")
    if intent == "ask_attendance":
        # Keypad callers answer with 7 (yes) / 8 (no).
        hint = (" Press 7 for yes, 8 for no."
                if state.language == "en" else
                " Haan ke liye 7, naa ke liye 8 dabayein.")
        agent_text = agent_text + hint
    return _menu_gather(call_id, state, agent_text)


@router.post("/exotel/status")
async def exotel_status(request: Request):
    """Status callback. Exotel sends CallSid, CallStatus, RecordingUrl
    (when Record=true) and CustomField (our job_id, when set)."""
    data = await _read_form_or_json(request)
    call_id = (data.get("CustomField") or data.get("CallSid") or "")
    status = (data.get("CallStatus") or data.get("Status") or "").lower()
    recording_url = data.get("RecordingUrl") or data.get("RecordingURL") or None
    mapping = {"completed": "completed", "failed": "failed",
               "no-answer": "no_answer", "busy": "no_answer",
               "canceled": "failed", "cancelled": "failed"}
    if call_id:
        conn = db.get_connection()
        try:
            db.update_call(conn, call_id, outcome=mapping.get(status, "in_progress"),
                           recording_url=recording_url)
        finally:
            conn.close()
    return JSONResponse({"ok": True, "status": status,
                         "recording_url": recording_url})


# ------------------------------------------------------- outbound ---
def should_retry_dial(job_status, call_outcome):
    """Retry a failed dial only. Never re-dial a job the student
    declined, and never re-dial a job that already went through.

    The dial itself cannot know about a decline (the decline happens
    during the call, after a successful dial), so the real enforcement
    is here + the UNIQUE(phone, drive, date) dedup in create_jobs:
    a declined student's job row already exists, so a re-trigger skips
    it as a duplicate instead of dialling again.
    """
    if job_status == "declined" or call_outcome == "declined":
        return False
    return job_status in ("failed", "retrying")


async def dial_one_exotel(semaphore, conn, job, students_by_phone, http_post=None):
    """Dial one Exotel job. Returns (job_id, status). Never raises.

    http_post is injectable for tests: a callable with the httpx.post
    signature. With no Exotel keys this is a dry run — jobs are logged
    as 'dry_run' and nothing is dialled.
    """
    import asyncio
    async with semaphore:
        job_id = job["job_id"]
        # A declined job is never re-dialled, even if re-triggered.
        row = conn.execute("SELECT status FROM outbound_jobs WHERE job_id = ?",
                           (job_id,)).fetchone()
        if row and row["status"] == "declined":
            return job_id, "declined"
        for attempt in range(MAX_RETRIES + 1):
            try:
                if not config.EXOTEL_CONFIGURED:
                    db.update_job(conn, job_id, status="dry_run")
                    return job_id, "dry_run"
                post = http_post or httpx.post
                # Exotel's flow-connect API wants From as 0 + 10 digits
                # (see _exotel_from_number) and rejects a localhost
                # StatusCallback it can never reach — both caused HTTP
                # 400 on the global host on 3 Dec 2026.
                data = {
                    "From": _exotel_from_number(job["phone"]),
                    "CallerId": config.EXOTEL_EXOPHONE.lstrip("+"),
                    # Url = the Exotel Flow that controls the call.
                    # The flow's Passthru applet points at our
                    # /exotel/inbound webhook (see README).
                    "Url": flow_url(),
                    "CallType": "trans",
                    # Record=true: Exotel records the call audio.
                    # Consent-only (see docs/DEMO_SCRIPT.md). The
                    # recording URL arrives in /exotel/status.
                    "Record": "true",
                    "TimeLimit": 600,
                    "CustomField": job_id,
                }
                if "localhost" not in config.PUBLIC_BASE_URL and "127.0.0.1" not in config.PUBLIC_BASE_URL:
                    data["StatusCallback"] = f"{config.PUBLIC_BASE_URL}/exotel/status"
                resp = post(
                    f"{config.EXOTEL_API_BASE}/v1/Accounts/{config.EXOTEL_SID}/Calls/connect",
                    auth=(config.EXOTEL_API_KEY, config.EXOTEL_API_TOKEN),
                    data=data,
                    timeout=15.0,
                )
                status_code = getattr(resp, "status_code", 200)
                if status_code >= 400:
                    # Keep the body's message: it names the bad field.
                    body = (getattr(resp, "text", "") or "")[:300]
                    raise RuntimeError(f"Exotel API HTTP {status_code}: {body}")
                try:
                    payload = resp.json()
                except Exception:
                    payload = {}
                call = payload.get("Call") if isinstance(payload, dict) else None
                exotel_sid = (call or {}).get("Sid") if isinstance(call, dict) else None
                db.update_job(conn, job_id, status="dialled")
                db.log_call(conn, job_id, channel="exotel", phone=job["phone"],
                            student_roll=job.get("student_roll"),
                            drive_id=job["drive_id"], outcome="in_progress")
                return job_id, "dialled"
            except Exception as exc:  # noqa: BLE001 — log it, retry, never crash
                if attempt < MAX_RETRIES:
                    db.update_job(conn, job_id, status="retrying", retry_count=attempt + 1)
                    await asyncio.sleep(RETRY_BACKOFF_S[attempt])
                    continue
                db.update_job(conn, job_id, status="failed", retry_count=attempt,
                              error=str(exc)[:500])
                return job_id, "failed"
        return job_id, "failed"


async def run_exotel_batch(jobs, students_by_phone, db_path=None, http_post=None):
    """Dial a list of Exotel jobs in parallel (max OUTBOUND_CONCURRENCY)."""
    import asyncio
    conn = db.get_connection(db_path)
    try:
        semaphore = asyncio.Semaphore(config.OUTBOUND_CONCURRENCY)
        return await asyncio.gather(
            *(dial_one_exotel(semaphore, conn, job, students_by_phone,
                              http_post=http_post) for job in jobs)
        )
    finally:
        conn.close()


@router.post("/exotel/outbound")
async def exotel_outbound(request: Request):
    """Trigger Exotel outbound. Body: {"phone": "+91...", "drive_id": ...}
    for one call, or {"drive_id": ...} alone to dial the whole
    outbound list for that drive. Dedup via create_jobs; with no Exotel
    keys this returns dry_run jobs and dials nothing.
    """
    body = {}
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    drive_id = str(body.get("drive_id") or DRIVES[0]["drive_id"])
    drive = find_drive(DRIVES, drive_id)
    if drive is None:
        return JSONResponse({"error": f"unknown drive_id: {drive_id}"}, status_code=400)
    phone = (body.get("phone") or "").strip()
    if phone:
        rows = [{"phone": phone, "student_roll": (body.get("student_roll") or "")}]
    else:
        from .data_loader import load_outbound_list
        rows = [r for r in load_outbound_list()
                if not r.get("drive_id") or r["drive_id"] == drive_id]
    conn = db.get_connection()
    try:
        created, skipped = create_jobs(conn, rows, drive_id, drive["date"])
    finally:
        conn.close()
    students_by_phone = {s["phone"]: s for s in STUDENTS}
    results = await run_exotel_batch(created, students_by_phone)
    status_map = dict(results)
    return {"provider": "exotel", "drive_id": drive_id, "drive_date": drive["date"],
            "exotel_configured": config.EXOTEL_CONFIGURED,
            "dry_run": not config.EXOTEL_CONFIGURED,
            "created": len(created), "skipped_duplicates": len(skipped),
            "jobs": [{"job_id": j["job_id"], "phone": j["phone"],
                      "status": status_map.get(j["job_id"])} for j in created],
            "skipped": skipped}
