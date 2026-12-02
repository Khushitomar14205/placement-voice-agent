"""FastAPI app: Twilio voice webhooks + simulator API + call log API.

Architecture (Gather-based, not streaming — see README why):
  Twilio <Gather input="speech"> -> Twilio transcribes -> POST /voice/turn
  -> rule-based dialogue (<100 ms) -> Sarvam TTS mp3 -> <Play>, or
  Twilio <Say> if Sarvam fails/slow. A call never goes silent: every
  error path still returns a <Say> apology + callback offer.

Gemini is OPTIONAL and only for open questions: 2.5 s timeout, and
any failure falls back to the rule-based reply. No Gemini key = no
Gemini, and everything still works.
"""
import time
import xml.sax.saxutils as sax

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import config, db
from .data_loader import find_drive, find_student_by_phone, load_drives, load_faq, load_outbound_list, load_students
from .dialogue import CallState, detect_language, handle_turn, reply
from .exotel import router as exotel_router
from .outbound import create_jobs, run_outbound_batch
from .speech import sarvam_tts

app = FastAPI(title="Placement Drive Assistant — MIET (MOCK data)")
app.include_router(exotel_router)
app.mount("/static", StaticFiles(directory=str(config.BASE_DIR / "static")), name="static")

STUDENTS = load_students()
DRIVES = load_drives()
FAQ = load_faq()
STATES = {}  # call_id -> CallState (memory within one call only)


def _state(call_id, drive_id=None, language="en"):
    if call_id not in STATES:
        STATES[call_id] = CallState(call_id, drive_id=drive_id, language=language)
    return STATES[call_id]


def _twiml(inner):
    return Response(content=f'<?xml version="1.0" encoding="UTF-8"?><Response>{inner}</Response>',
                    media_type="application/xml")


def _gather(say_text, action, language="en", play_url=None):
    """One turn: speak (Play mp3 if we have one, else Say), then listen."""
    lang = "hi-IN" if language == "hi" else "en-IN"
    if play_url:
        spoken = f'<Play>{sax.escape(play_url)}</Play>'
    else:
        from .speech import twilio_say_xml
        spoken = twilio_say_xml(say_text, language)
    return (f'<Gather input="speech" language="{lang}" timeout="5" '
            f'speechTimeout="auto" action="{sax.escape(action)}" method="POST">'
            f"{spoken}</Gather>"
            f'<Say voice="Polly.Joanna" language="en-IN">I did not hear anything. '
            f"Please call back, or say callback for a callback from the placement office.</Say>"
            f"<Hangup/>")


def _speak_reply(call_id, state, text):
    """Try Sarvam TTS (max 2 s). Return (play_url or None, tts_ms, used_fallback)."""
    start = time.time()
    audio, used_fallback = sarvam_tts(text, state.language)
    tts_ms = (time.time() - start) * 1000
    if audio is None:
        return None, tts_ms, True
    fname = f"{call_id}_{state.turn_no}.mp3"
    (config.AUDIO_DIR / fname).write_bytes(audio)
    return f"{config.PUBLIC_BASE_URL}/static/audio/{fname}", tts_ms, used_fallback


def _maybe_gemini(text, drive):
    """Optional Gemini paraphrase for open questions. 2.5 s timeout, else None.

    Only called when the rule engine said out_of_scope. The prompt is
    grounded in the mock drive data so Gemini cannot invent a date/CTC.
    """
    if not config.GEMINI_CONFIGURED:
        return None
    try:
        prompt = (
            "You are the MIET placement drive assistant. Answer ONLY from this data, "
            f"in one short sentence: company={drive['company']}, date={drive['date']}, "
            f"venue={drive['venue']}, CTC={drive['ctc_lpa']} LPA, rounds={drive['rounds']}, "
            f"documents={drive['documents']}. If the question is not about placement "
            "drives, say 'I cannot help with that.' Question: " + text
        )
        resp = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
            params={"key": config.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=2.5,
        )
        resp.raise_for_status()
        parts = resp.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip() or None
    except Exception:
        return None


@app.on_event("startup")
def _startup():
    db.init_db()


@app.get("/health")
def health():
    return {"status": "ok", "twilio_configured": config.TWILIO_CONFIGURED,
            "exotel_configured": config.EXOTEL_CONFIGURED,
            "sarvam_configured": config.SARVAM_CONFIGURED,
            "gemini_configured": config.GEMINI_CONFIGURED,
            "students": len(STUDENTS), "drives": len(DRIVES), "mock_data": True}


@app.get("/simulator")
def simulator():
    return FileResponse(str(config.BASE_DIR / "static" / "simulator.html"))


# ---------------------------------------------------------------- voice ---
@app.post("/voice/inbound")
async def voice_inbound(request: Request):
    form = await request.form()
    call_id = str(form.get("CallSid") or db.new_call_id())
    conn = db.get_connection()
    try:
        db.log_call(conn, call_id, channel="phone", phone=str(form.get("From") or ""),
                    outcome="in_progress")
    finally:
        conn.close()
    state = _state(call_id)
    greeting = reply("greeting", "en")
    return _twiml(_gather(greeting, f"/voice/turn?call_id={call_id}", "en"))


@app.post("/voice/outbound")
async def voice_outbound(request: Request):
    """Twilio calls this when an outbound call is answered."""
    call_id = request.query_params.get("call_id") or db.new_call_id()
    form = await request.form()
    phone = str(form.get("To") or "")
    student = find_student_by_phone(STUDENTS, phone)
    drive = DRIVES[0]
    state = _state(call_id, drive_id=drive["drive_id"],
                   language=(student["language_pref"] if student else "en"))
    if student:
        state.student = student  # outbound: we called them, so we know who they are
        lang = state.language
        if lang == "hi":
            greeting = (f"Namaste {student['name']}, main MIET placement office se bol rahi hoon. "
                        f"{drive['company']} ka drive {drive['date']} ko hai, {drive['venue']} mein, {drive['slot_time']}. "
                        f"Kya aap attend karenge?")
        else:
            greeting = (f"Hello {student['name']}, this is the MIET placement office. "
                        f"The {drive['company']} drive is on {drive['date']}, {drive['venue']}, {drive['slot_time']}. "
                        f"Will you be attending?")
    else:
        greeting = reply("greeting", "en")
    return _twiml(_gather(greeting, f"/voice/turn?call_id={call_id}", state.language))


@app.post("/voice/turn")
async def voice_turn(request: Request):
    call_id = request.query_params.get("call_id") or db.new_call_id()
    form = await request.form()
    user_text = str(form.get("SpeechResult") or "")
    state = _state(call_id)
    conn = db.get_connection()
    try:
        start = time.time()
        # Twilio already did STT (Gather). Dialogue is rule-based and fast.
        t0 = time.time()
        agent_text, intent, lang = handle_turn(state, user_text, STUDENTS, DRIVES, FAQ)
        dialogue_ms = (time.time() - t0) * 1000
        # Optional Gemini only for out-of-scope questions, with fallback.
        if intent == "out_of_scope":
            gemini_text = _maybe_gemini(user_text, find_drive(DRIVES, state.drive_id) or DRIVES[0])
            if gemini_text and "cannot help" not in gemini_text.lower():
                agent_text, intent = gemini_text, "gemini_answer"
        play_url, tts_ms, _fb = _speak_reply(call_id, state, agent_text)
        total_ms = (time.time() - start) * 1000
        db.log_turn(conn, call_id, state.turn_no, user_text, agent_text, lang, intent,
                    stt_ms=0.0, dialogue_ms=dialogue_ms, tts_ms=tts_ms, total_ms=total_ms)
        if intent == "goodbye" or state.callback_requested:
            db.update_call(conn, call_id,
                           outcome="callback_requested" if state.callback_requested else "completed")
            from .speech import twilio_say_xml
            inner = (f"<Play>{sax.escape(play_url)}</Play>" if play_url
                     else twilio_say_xml(agent_text, lang)) + "<Hangup/>"
            return _twiml(inner)
        return _twiml(_gather(agent_text, f"/voice/turn?call_id={call_id}", lang, play_url=play_url))
    except Exception as exc:  # noqa: BLE001 — a call must never go silent
        db.update_call(conn, call_id, outcome="failed", error=str(exc)[:500])
        from .speech import twilio_say_xml
        fallback = reply("fallback", state.language)
        return _twiml(twilio_say_xml(fallback, state.language) + "<Hangup/>")
    finally:
        conn.close()


@app.post("/voice/status")
async def voice_status(request: Request):
    form = await request.form()
    call_id = str(form.get("CallSid") or "")
    status = str(form.get("CallStatus") or "")
    recording_url = str(form.get("RecordingUrl") or "") or None
    mapping = {"completed": "completed", "failed": "failed",
               "no-answer": "no_answer", "busy": "no_answer", "canceled": "failed"}
    if call_id:
        conn = db.get_connection()
        try:
            db.update_call(conn, call_id, outcome=mapping.get(status, "in_progress"),
                           recording_url=recording_url)
        finally:
            conn.close()
    return JSONResponse({"ok": True, "status": status})


# ------------------------------------------------------- simulator + API ---
@app.post("/api/simulate/turn")
async def simulate_turn(request: Request):
    """Text-in, text-out version of a call turn. No phone needed.

    Body: {"call_id": optional, "text": "...", "drive_id": optional,
           "use_gemini": false}
    Used by the simulator page and by the load test.
    """
    body = await request.json()
    text = str(body.get("text") or "")
    call_id = str(body.get("call_id") or db.new_call_id("sim"))
    state = _state(call_id, drive_id=body.get("drive_id") or DRIVES[0]["drive_id"])
    conn = db.get_connection()
    try:
        start = time.time()
        t0 = time.time()
        agent_text, intent, lang = handle_turn(state, text, STUDENTS, DRIVES, FAQ)
        dialogue_ms = (time.time() - t0) * 1000
        if intent == "out_of_scope" and body.get("use_gemini"):
            drive = find_drive(DRIVES, state.drive_id) or DRIVES[0]
            gemini_text = _maybe_gemini(text, drive)
            if gemini_text and "cannot help" not in gemini_text.lower():
                agent_text, intent = gemini_text, "gemini_answer"
        total_ms = (time.time() - start) * 1000
        if state.turn_no == 1:
            db.log_call(conn, call_id, channel="simulator", drive_id=state.drive_id,
                        language=lang, outcome="in_progress")
        db.log_turn(conn, call_id, state.turn_no, text, agent_text, lang, intent,
                    dialogue_ms=dialogue_ms, total_ms=total_ms)
        return {"call_id": call_id, "reply": agent_text, "intent": intent,
                "language": lang, "verified": state.verified,
                "student": state.student["name"] if state.student else None,
                "drive_id": state.drive_id, "callback_requested": state.callback_requested,
                "latency_ms": round(total_ms, 2), "dialogue_ms": round(dialogue_ms, 2)}
    finally:
        conn.close()


@app.post("/trigger/outbound")
async def trigger_outbound(request: Request):
    """Easy trigger: POST {"drive_id": "cognizant-genc"} to dial the list.

    Uses data/outbound_list.csv by default (5 mock students). With no
    Twilio keys this returns dry_run jobs and dials nothing.
    """
    body = await request.json() if await request.body() else {}
    drive_id = str(body.get("drive_id") or DRIVES[0]["drive_id"])
    drive = find_drive(DRIVES, drive_id)
    if drive is None:
        return JSONResponse({"error": f"unknown drive_id: {drive_id}"}, status_code=400)
    rows = [r for r in load_outbound_list() if not r.get("drive_id")
            or r["drive_id"] == drive_id]
    conn = db.get_connection()
    try:
        created, skipped = create_jobs(conn, rows, drive_id, drive["date"])
    finally:
        conn.close()
    students_by_phone = {s["phone"]: s for s in STUDENTS}
    results = await run_outbound_batch(created, students_by_phone)
    status_map = dict(results)
    return {"drive_id": drive_id, "drive_date": drive["date"],
            "twilio_configured": config.TWILIO_CONFIGURED,
            "dry_run": not config.TWILIO_CONFIGURED,
            "created": len(created), "skipped_duplicates": len(skipped),
            "jobs": [{"job_id": j["job_id"], "phone": j["phone"],
                      "status": status_map.get(j["job_id"])} for j in created],
            "skipped": skipped}


@app.get("/calls")
def list_calls_endpoint(outcome: str = None, phone: str = None, limit: int = 50):
    conn = db.get_connection()
    try:
        return db.list_calls(conn, outcome=outcome, phone=phone, limit=limit)
    finally:
        conn.close()


@app.get("/calls/{call_id}")
def get_call_endpoint(call_id: str):
    conn = db.get_connection()
    try:
        call = db.get_call(conn, call_id)
    finally:
        conn.close()
    if call is None:
        return JSONResponse({"error": "call not found"}, status_code=404)
    return call
