"""Tests for the spoken Exotel Voicebot (app/voicebot.py).

No live phone calls, no API keys, no network: Sarvam STT/TTS are
replaced with fakes injected via app.state, and the SQLite log goes
to a temp file per test. The real WebSocket path is exercised with
starlette's TestClient.
"""
import base64
import math
import struct
import time

import pytest
from fastapi.testclient import TestClient

from app import db as dbmod
from app import voicebot


# ------------------------------------------------------------------ fakes
def make_pcm(seconds=0.4, amplitude=12000, freq=440.0):
    """Loud sine PCM (speech-like for the energy VAD)."""
    n = int(seconds * voicebot.SAMPLE_RATE)
    frames = []
    for i in range(n):
        v = int(amplitude * math.sin(2 * math.pi * freq * i
                                     / voicebot.SAMPLE_RATE))
        frames.append(struct.pack("<h", v))
    return b"".join(frames)


SILENCE_FRAME = b"\x00" * voicebot.FRAME_BYTES  # 20 ms of silence


def pcm_to_messages(pcm_bytes, chunk=3200):
    """Raw PCM -> base64 media payloads the way Exotel sends them."""
    return [base64.b64encode(pcm_bytes[i: i + chunk]).decode("ascii")
            for i in range(0, len(pcm_bytes), chunk)]


class FakeSTT:
    """Returns queued transcripts, one per utterance. None = empty STT."""

    def __init__(self, transcripts):
        self.queue = list(transcripts)
        self.calls = []

    async def transcribe(self, pcm_bytes, language="en"):
        self.calls.append((len(pcm_bytes), language))
        if not self.queue:
            return None, 5.0
        return self.queue.pop(0), 5.0


class FakeTTS:
    """Returns fixed PCM for any text (3200+ bytes, one Exotel chunk)."""

    def __init__(self, pcm_bytes=None):
        self.pcm = pcm_bytes if pcm_bytes is not None else make_pcm(0.4)
        self.calls = []

    async def synthesize(self, text, language="en"):
        self.calls.append((text, language))
        return self.pcm, 3.0


class FailingTTS:
    """Simulates Sarvam being down: no audio at all."""

    async def synthesize(self, text, language="en"):
        return None, 3.0


# ---------------------------------------------------------------- fixtures
@pytest.fixture()
def client(tmp_path):
    """TestClient with a temp DB and injectable fake speech clients."""
    db_path = str(tmp_path / "voicebot_test.db")
    dbmod.init_db(db_path)
    voicebot.app.state.db_path = db_path
    voicebot.app.state.stt_client = FakeSTT([])
    voicebot.app.state.tts_client = FakeTTS()
    yield TestClient(voicebot.app)
    voicebot.app.state.stt_client = None
    voicebot.app.state.tts_client = None
    voicebot.app.state.db_path = None


def _get_call(db_path, call_id):
    conn = dbmod.get_connection(db_path)
    try:
        return dbmod.get_call(conn, call_id)
    finally:
        conn.close()


def _send_utterance(ws, speech_seconds=1.0, silence_seconds=0.8):
    """Send one spoken utterance: speech frames, then silence so the
    VAD fires the end-of-utterance boundary."""
    speech = make_pcm(speech_seconds)
    for payload in pcm_to_messages(speech):
        ws.send_json({"event": "media",
                      "media": {"payload": payload}})
    silence = SILENCE_FRAME * int(silence_seconds * 50)
    for payload in pcm_to_messages(silence):
        ws.send_json({"event": "media",
                      "media": {"payload": payload}})


def _start_call(ws, call_id, phone):
    ws.send_json({"event": "connected"})
    ws.send_json({"event": "start", "CallSid": call_id, "CallFrom": phone,
                  "streamSid": f"stream-{call_id}"})
    greeting = ws.receive_json()          # the greeting media message
    assert greeting["event"] == "media"
    time.sleep(0.6)                       # let the greeting finish streaming


def _map_caller(monkeypatch, phone, student_id):
    monkeypatch.setattr(voicebot, "load_test_mapping",
                        lambda path=None: {phone: student_id})


# ------------------------------------------------------------------- tests
def test_media_event_buffered_no_crash(client, tmp_path):
    """(a) A media event with a fake PCM payload is buffered, not crashed on."""
    db_path = voicebot.app.state.db_path
    with client.websocket_connect("/stream") as ws:
        ws.send_json({"event": "media",
                      "media": {"payload": pcm_to_messages(make_pcm(0.2))[0]}})
        ws.send_json({"event": "stop"})
        time.sleep(0.3)
    conn = dbmod.get_connection(db_path)
    try:
        calls = dbmod.list_calls(conn, limit=10)
    finally:
        conn.close()
    assert len(calls) == 1
    assert calls[0]["channel"] == "exotel-voicebot"


def test_vad_utterance_boundary():
    """(b) Utterance boundary fires after ~700 ms of silence."""
    vad = voicebot.VoiceActivityDetector()
    for _ in range(40):
        vad.feed(SILENCE_FRAME)
    assert not vad.utterance_complete()
    for _ in range(20):
        assert vad.feed(make_pcm(0.02)) is True
    assert not vad.utterance_complete()
    for _ in range(35):
        vad.feed(SILENCE_FRAME)
    assert vad.utterance_complete()
    assert vad.has_enough_speech()


def test_spoken_eligibility_reply_chunked(client, monkeypatch):
    """(c) Transcribed 'Am I eligible?' -> eligibility reply, media
    chunked in 320-byte multiples, each >= 3.2 KB."""
    db_path = voicebot.app.state.db_path
    _map_caller(monkeypatch, "+919999999999", "S001")
    voicebot.app.state.stt_client = FakeSTT(["Am I eligible?"])
    with client.websocket_connect("/stream") as ws:
        _start_call(ws, "vb-test-elig", "+919999999999")
        _send_utterance(ws)
        reply = ws.receive_json()
        assert reply["event"] == "media"
        payload = base64.b64decode(reply["media"]["payload"])
        assert len(payload) % 320 == 0
        assert len(payload) >= 3200
        time.sleep(0.6)
    call = _get_call(db_path, "vb-test-elig")
    assert call is not None
    assert len(call["turns"]) == 1
    turn = call["turns"][0]
    assert turn["intent"] == "eligibility"
    assert turn["user_text"] == "Am I eligible?"
    assert "eligible" in turn["agent_text"].lower()
    assert turn["stt_ms"] > 0 and turn["dialogue_ms"] >= 0


def test_hello_after_greeting_goes_to_verification(client):
    """Real call, 3 Dec 2026: the opening greeting was spoken at pickup,
    the caller said "Hello.", and the agent greeted AGAIN with the same
    sentence. End to end, that hello must get the verify prompt."""
    db_path = voicebot.app.state.db_path
    voicebot.app.state.stt_client = FakeSTT(["Hello."])
    with client.websocket_connect("/stream") as ws:
        _start_call(ws, "vb-test-hello", "+918439901451")
        _send_utterance(ws)
        time.sleep(0.6)
    call = _get_call(db_path, "vb-test-hello")
    assert call is not None
    assert len(call["turns"]) == 1
    turn = call["turns"][0]
    assert turn["user_text"] == "Hello."
    assert turn["intent"] == "verify_prompt"
    assert "Namaste, this is" not in turn["agent_text"]
    assert "roll number" in turn["agent_text"].lower()


def test_hindi_transcription_path(client, monkeypatch):
    """(d) Hindi transcription -> Hindi reply, language recorded as hi."""
    db_path = voicebot.app.state.db_path
    _map_caller(monkeypatch, "+919999999998", "S002")
    voicebot.app.state.stt_client = FakeSTT(["CTC kitni hai?"])
    with client.websocket_connect("/stream") as ws:
        _start_call(ws, "vb-test-hindi", "+919999999998")
        _send_utterance(ws)
        ws.receive_json()  # reply media
        time.sleep(0.6)
    call = _get_call(db_path, "vb-test-hindi")
    turn = call["turns"][0]
    assert turn["intent"] == "ctc"
    assert turn["language"] == "hi"


def test_decline_phrase_logs_declined(client, monkeypatch):
    """(e) Spoken 'I won't attend' hits the decline intent and is
    logged as outcome declined (never retried)."""
    db_path = voicebot.app.state.db_path
    _map_caller(monkeypatch, "+919999999999", "S001")
    voicebot.app.state.stt_client = FakeSTT(["I won't attend, sorry"])
    with client.websocket_connect("/stream") as ws:
        _start_call(ws, "vb-test-decline", "+919999999999")
        _send_utterance(ws)
        ws.receive_json()  # decline reply media
        time.sleep(0.8)
    call = _get_call(db_path, "vb-test-decline")
    assert call["turns"][0]["intent"] == "declined"
    assert "will not attend" in call["turns"][0]["agent_text"]
    assert call["outcome"] == "declined"


def test_out_of_scope_declines_and_offers_callback(client, monkeypatch):
    """(f) Out-of-scope question is declined plainly + callback offered."""
    db_path = voicebot.app.state.db_path
    _map_caller(monkeypatch, "+919999999999", "S001")
    voicebot.app.state.stt_client = FakeSTT(["What is the weather today?"])
    with client.websocket_connect("/stream") as ws:
        _start_call(ws, "vb-test-oos", "+919999999999")
        _send_utterance(ws)
        ws.receive_json()  # reply media
        time.sleep(0.6)
    call = _get_call(db_path, "vb-test-oos")
    turn = call["turns"][0]
    assert turn["intent"] == "out_of_scope"
    assert "callback" in turn["agent_text"].lower()


def test_dtmf_digit_accepted_during_spoken_call(client, monkeypatch):
    """(g) A DTMF digit event during a spoken call is accepted as input."""
    db_path = voicebot.app.state.db_path
    _map_caller(monkeypatch, "+919999999999", "S001")
    with client.websocket_connect("/stream") as ws:
        _start_call(ws, "vb-test-dtmf", "+919999999999")
        ws.send_json({"event": "dtmf", "digits": "2"})
        reply = ws.receive_json()
        assert reply["event"] == "media"
        time.sleep(0.6)
    call = _get_call(db_path, "vb-test-dtmf")
    assert call["turns"][0]["intent"] == "date"


def test_empty_stt_reprompts_once_then_ends(client, monkeypatch):
    """(h) Empty STT re-prompts once, then offers a callback and ends."""
    db_path = voicebot.app.state.db_path
    _map_caller(monkeypatch, "+919999999999", "S001")
    voicebot.app.state.stt_client = FakeSTT([None, None])
    with client.websocket_connect("/stream") as ws:
        _start_call(ws, "vb-test-empty", "+919999999999")
        _send_utterance(ws)
        ws.receive_json()  # re-prompt media
        time.sleep(0.6)
        _send_utterance(ws)
        ws.receive_json()  # callback offer media
        ws.receive_json()  # goodbye media
        time.sleep(0.8)
    call = _get_call(db_path, "vb-test-empty")
    assert call["outcome"] == "callback_requested"


def test_two_simultaneous_calls_keep_separate_state(client, monkeypatch):
    """(i) Two simultaneous WebSocket connections keep separate state."""
    db_path = voicebot.app.state.db_path
    monkeypatch.setattr(
        voicebot, "load_test_mapping",
        lambda path=None: {"+919999999999": "S001",
                           "+919999999998": "S002"})
    voicebot.app.state.stt_client = FakeSTT(["Am I eligible?",
                                             "What is the CTC?"])
    with client.websocket_connect("/stream") as ws_a, \
            client.websocket_connect("/stream") as ws_b:
        _start_call(ws_a, "vb-test-a", "+919999999999")
        _start_call(ws_b, "vb-test-b", "+919999999998")
        _send_utterance(ws_a)
        ws_a.receive_json()  # A's reply
        time.sleep(0.6)
        _send_utterance(ws_b)
        ws_b.receive_json()  # B's reply
        time.sleep(0.6)
    call_a = _get_call(db_path, "vb-test-a")
    call_b = _get_call(db_path, "vb-test-b")
    assert call_a["turns"][0]["user_text"] == "Am I eligible?"
    assert call_a["turns"][0]["intent"] == "eligibility"
    assert call_b["turns"][0]["user_text"] == "What is the CTC?"
    assert call_b["turns"][0]["intent"] == "ctc"
    assert call_a["student_roll"] == "2024001"
    assert call_b["student_roll"] == "2024002"


def test_no_sarvam_closes_cleanly(client, monkeypatch):
    """No Sarvam key and no injected clients -> stream closes cleanly
    with the reason logged, never leaving a caller in silence."""
    db_path = voicebot.app.state.db_path
    voicebot.app.state.stt_client = None
    voicebot.app.state.tts_client = None
    monkeypatch.setattr(voicebot.config, "SARVAM_CONFIGURED", False)
    with client.websocket_connect("/stream") as ws:
        ws.send_json({"event": "connected"})
        ws.send_json({"event": "start", "CallSid": "vb-test-nosarvam",
                      "CallFrom": "+919999999999"})
        with pytest.raises(Exception):
            ws.receive_json()  # server closes the socket
    call = _get_call(db_path, "vb-test-nosarvam")
    assert call["outcome"] == "failed"
    assert "sarvam_not_configured" in (call["error"] or "")


def test_interruption_stops_reply(tmp_path):
    """Barge-in: sustained speech arriving while a reply streams
    stops the reply. Needs >= 300 ms of speech (MIN_SPEECH_FRAMES):
    a shorter blip is noise, not an interruption."""
    import asyncio

    db_path = str(tmp_path / "interrupt.db")
    dbmod.init_db(db_path)

    async def _run():
        sent = []

        async def _send(event):
            sent.append(event)

        call = voicebot.VoicebotCall(
            "vb-test-interrupt", "+919999999999", _send,
            FakeSTT([]), FakeTTS(pcm_bytes=make_pcm(2.0)),
            db_path=db_path)
        task = asyncio.create_task(call.speak("Hello, this is a long reply."))
        await asyncio.sleep(0.2)
        await call.on_media(
            base64.b64encode(make_pcm(0.4)).decode("ascii"))
        status, _ms = await task
        return status, len(sent), call

    status, sent_count, call = asyncio.run(_run())
    assert status == "interrupted"
    assert sent_count == 1  # only the first chunk went out
    assert call.interrupted_turns == 1


def test_noise_while_speaking_does_not_interrupt(tmp_path):
    """Line noise / silence / a short 'hmm' while the agent speaks
    must NOT cut the reply off mid-sentence (first real calls, 2 Dec
    2026: replies were cut by exactly this)."""
    import asyncio

    db_path = str(tmp_path / "noise.db")
    dbmod.init_db(db_path)

    async def _run():
        sent = []

        async def _send(event):
            sent.append(event)

        call = voicebot.VoicebotCall(
            "vb-test-noise", "+919999999999", _send,
            FakeSTT([]), FakeTTS(pcm_bytes=make_pcm(2.0)),
            db_path=db_path)
        task = asyncio.create_task(call.speak("Hello, this is a long reply."))
        await asyncio.sleep(0.2)
        # 0.4 s of silence, then a 0.1 s loud blip (5 frames < 15).
        await call.on_media(
            base64.b64encode(b"\x00" * 6400).decode("ascii"))
        await call.on_media(
            base64.b64encode(make_pcm(0.1)).decode("ascii"))
        status, _ms = await task
        return status, call

    status, call = asyncio.run(_run())
    assert status == "done"
    assert call.interrupted_turns == 0


def test_chunking_rules():
    """Every media chunk is a 320-byte multiple, >= 3.2 KB, <= 100 KB."""
    for size in (100, 3200, 3201, 6400, 100 * 1024, 250_000):
        chunks = voicebot.chunk_pcm_for_exotel(b"\x01" * size)
        assert chunks, size
        for c in chunks:
            raw = base64.b64decode(c)
            assert len(raw) % 320 == 0, size
            assert 3200 <= len(raw) <= 100 * 1024, (size, len(raw))


def test_greeting_served_from_cache_without_tts(tmp_path, monkeypatch):
    """Cached greeting streams at once and never calls TTS (the fix
    for the ~22 s first-greeting delay on a real call: Sarvam's cold
    TTS start is slower than Exotel's 10 s session limit)."""
    import asyncio

    from app.dialogue import reply as dialogue_reply

    db_path = str(tmp_path / "cache.db")
    dbmod.init_db(db_path)
    cached_pcm = make_pcm(0.4)
    greeting = dialogue_reply("greeting", "en")
    monkeypatch.setitem(voicebot.GREETING_CACHE, (greeting, "en"), cached_pcm)
    fake_tts = FakeTTS()

    async def _run():
        sent = []

        async def _send(event):
            sent.append(event)

        call = voicebot.VoicebotCall(
            "vb-test-cache", "+919999999999", _send,
            FakeSTT([]), fake_tts, db_path=db_path)
        status, tts_ms = await call.speak(greeting, language="en")
        return status, tts_ms, sent

    status, tts_ms, sent = asyncio.run(_run())
    assert status == "done"
    assert tts_ms == 0.0
    assert fake_tts.calls == []  # TTS never called for a cached greeting
    assert sent and sent[0]["event"] == "media"


def test_passthru_accepts_get(client):
    """Exotel's Passthru applet calls the URL with GET (observed
    405 Method Not Allowed on the real call): both methods must work."""
    resp = client.get("/voicebot/passthru?CallSid=vb-test-1&CallStatus=completed")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


def test_find_outbound_job_detects_outbound(tmp_path):
    """A 'dialled' job for the number (recent) means the agent called
    the student: outbound. No job, or a stale one, means inbound."""
    db_path = str(tmp_path / "jobs.db")
    dbmod.init_db(db_path)
    conn = dbmod.get_connection(db_path)
    now = time.time()
    conn.execute(
        "INSERT INTO outbound_jobs (job_id, phone, drive_id, call_date, "
        "student_roll, status, created_at, updated_at) "
        "VALUES ('j1', '+919999999999', 'tcs-nqt', '2026-12-09', '2024002', "
        "'dialled', ?, ?)", (now - 60, now - 60))
    conn.execute(
        "INSERT INTO outbound_jobs (job_id, phone, drive_id, call_date, "
        "student_roll, status, created_at, updated_at) "
        "VALUES ('j2', '+918888888888', 'cognizant-genc', '2026-12-09', "
        "'2024001', 'dialled', ?, ?)", (now - 3600, now - 3600))
    conn.commit()
    assert voicebot.find_outbound_job(conn, "+919999999999") == ("j1", "tcs-nqt")
    assert voicebot.find_outbound_job(conn, "919999999999") == ("j1", "tcs-nqt")
    assert voicebot.find_outbound_job(conn, "+917777777777") is None
    assert voicebot.find_outbound_job(conn, "+918888888888") is None  # stale
    conn.execute("UPDATE outbound_jobs SET status = 'failed' WHERE job_id = 'j1'")
    conn.commit()
    assert voicebot.find_outbound_job(conn, "+919999999999") is None


def _start_call_nested(ws, call_id, phone_from, phone_to):
    """The real Exotel start event: call context is nested in `start`
    (start.call_sid, start.from, start.to), NOT top-level."""
    ws.send_json({"event": "connected"})
    ws.send_json({"event": "start", "sequence_number": "1",
                  "stream_sid": f"MZ-{call_id}",
                  "start": {"stream_sid": f"MZ-{call_id}",
                            "call_sid": call_id,
                            "account_sid": "ACtest",
                            "from": phone_from, "to": phone_to,
                            "custom_parameters": {}}})
    greeting = ws.receive_json()          # the greeting media message
    assert greeting["event"] == "media"
    time.sleep(0.6)                       # let the greeting finish streaming


def test_nested_start_event_outbound_announces_drive(client, monkeypatch):
    """Real Exotel shape, outbound: from = the ExoPhone, to = the
    student's number, and a 'dialled' job exists for it. The agent
    must know it called the student and announce the drive after
    verification — not ask 'How can I help you?'."""
    db_path = voicebot.app.state.db_path
    conn = dbmod.get_connection(db_path)
    now = time.time()
    conn.execute(
        "INSERT INTO outbound_jobs (job_id, phone, drive_id, call_date, "
        "student_roll, status, created_at, updated_at) "
        "VALUES ('j-out', '+919999999999', 'cognizant-genc', '2026-12-09', "
        "'2024002', 'dialled', ?, ?)", (now - 60, now - 60))
    conn.commit()
    conn.close()
    voicebot.app.state.stt_client = FakeSTT(["2024002", "CSE AI ML"])
    with client.websocket_connect("/stream") as ws:
        _start_call_nested(ws, "CA-out-1", "+918040270112", "+919999999999")
        _send_utterance(ws)
        ws.receive_json()  # verify_need_branch media
        time.sleep(0.6)
        _send_utterance(ws)
        ws.receive_json()  # verified media
        time.sleep(0.8)
    call = _get_call(db_path, "CA-out-1")  # real Exotel call_sid, not vb-*
    assert call["turns"][1]["intent"] == "verified"
    assert "Cognizant" in call["turns"][1]["agent_text"]
    assert "How can I help" not in call["turns"][1]["agent_text"]


def test_nested_start_event_inbound_takes_request(client):
    """Same real shape, inbound: the student dialled in (from = their
    number, to = the ExoPhone), no job. After verification the agent
    takes their request."""
    voicebot.app.state.stt_client = FakeSTT(["2024002", "CSE AI ML"])
    db_path = voicebot.app.state.db_path
    with client.websocket_connect("/stream") as ws:
        _start_call_nested(ws, "CA-in-1", "+919999999999", "+918040270112")
        _send_utterance(ws)
        ws.receive_json()  # verify_need_branch media
        time.sleep(0.6)
        _send_utterance(ws)
        ws.receive_json()  # verified media
        time.sleep(0.8)
    call = _get_call(db_path, "CA-in-1")
    assert call["turns"][1]["intent"] == "verified"
    assert "How can I help" in call["turns"][1]["agent_text"]
    assert "Cognizant" not in call["turns"][1]["agent_text"]


def test_short_yes_reaches_dialogue(client):
    """A short 'yes' (~200 ms) to the attendance question must still
    be heard: the utterance bar is 100 ms, not the 300 ms barge-in
    bar (3 Dec 2026: 'yes' got no reply at all)."""
    db_path = voicebot.app.state.db_path
    conn = dbmod.get_connection(db_path)
    now = time.time()
    conn.execute(
        "INSERT INTO outbound_jobs (job_id, phone, drive_id, call_date, "
        "student_roll, status, created_at, updated_at) "
        "VALUES ('j-short', '+919999999999', 'cognizant-genc', '2026-12-09', "
        "'2024002', 'dialled', ?, ?)", (now - 60, now - 60))
    conn.commit()
    conn.close()
    voicebot.app.state.stt_client = FakeSTT(
        ["2024002", "CSE AI ML", "thank you", "yes"])
    with client.websocket_connect("/stream") as ws:
        _start_call_nested(ws, "CA-short-1", "+918040270112", "+919999999999")
        _send_utterance(ws)
        ws.receive_json()  # verify_need_branch media
        time.sleep(0.6)
        _send_utterance(ws)
        ws.receive_json()  # verified media
        time.sleep(0.6)
        _send_utterance(ws)
        ws.receive_json()  # ask_attendance media
        time.sleep(0.6)
        _send_utterance(ws, speech_seconds=0.2)  # a quick "yes"
        ws.receive_json()  # attendance_yes media
        time.sleep(0.8)
    call = _get_call(db_path, "CA-short-1")
    assert call["turns"][3]["intent"] == "goodbye"
    assert "see you" in call["turns"][3]["agent_text"].lower()
    # The outbound call is over: its job is finished, so a later
    # inbound call from the same number is not mistaken for outbound.
    conn = dbmod.get_connection(db_path)
    row = conn.execute(
        "SELECT status FROM outbound_jobs WHERE job_id = 'j-short'").fetchone()
    assert row[0] == "completed"
    assert voicebot.find_outbound_job(conn, "+919999999999") is None
    conn.close()


def test_silence_frames_do_not_reset_idle_timer(tmp_path):
    """Silence must NOT refresh the idle timer: Exotel streams audio
    continuously, so refreshing `last_activity` on every chunk meant
    the 8 s silence re-prompt never fired on a live call (real
    silence call, 3 Dec 2026: 60 s, 0 turns, no re-prompt). Only
    speech frames move the timer."""
    import asyncio

    db_path = str(tmp_path / "idle.db")
    dbmod.init_db(db_path)

    async def _run():
        async def _send(event):
            pass

        call = voicebot.VoicebotCall(
            "vb-test-idle", "+919999999999", _send,
            FakeSTT([]), FakeTTS(), db_path=db_path)
        call.last_activity = 1000.0
        # 2 s of pure silence frames: the timer must not move.
        await call.on_media(
            base64.b64encode(b"\x00" * 6400).decode("ascii"))
        assert call.last_activity == 1000.0
        # 0.2 s of speech: the timer must move to now.
        await call.on_media(
            base64.b64encode(make_pcm(0.2)).decode("ascii"))
        assert call.last_activity > 1000.0
        return call

    asyncio.run(_run())


def test_passthru_unknown_status_keeps_outcome(client):
    """An unrecognised Exotel status in /voicebot/passthru must NOT
    rewrite the call outcome: it used to default to "completed" and
    overwrite e.g. a "no_answer" (real silence call, 3 Dec 2026).
    The recording URL is still saved when present."""
    db_path = voicebot.app.state.db_path
    with client.websocket_connect("/stream") as ws:
        _start_call(ws, "CA-passthru-1", "+919999999999")
        ws.send_json({"event": "stop"})
        time.sleep(0.3)
    before = _get_call(db_path, "CA-passthru-1")
    assert before["outcome"] == "no_answer"  # 0 turns, hung up
    resp = client.post("/voicebot/passthru", params={
        "CallSid": "CA-passthru-1", "CallStatus": "ringing",
        "RecordingUrl": "https://example.com/rec.mp3"})
    assert resp.status_code == 200
    after = _get_call(db_path, "CA-passthru-1")
    assert after["outcome"] == "no_answer"
    assert after["recording_url"] == "https://example.com/rec.mp3"
    # A recognised status still applies.
    client.post("/voicebot/passthru", params={
        "CallSid": "CA-passthru-1", "CallStatus": "completed"})
    assert _get_call(db_path, "CA-passthru-1")["outcome"] == "completed"


def test_outbound_job_matches_bracketed_phone(tmp_path):
    """A job whose stored phone still has "<>" from the trigger
    template ("+91<8439901451>", real parallel calls 3 Dec 2026)
    must still match the caller's number: the old SQL compared the
    raw last 10 characters, kept the ">", and the call was treated
    as inbound — so it announced no drive."""
    db_path = str(tmp_path / "bracket.db")
    dbmod.init_db(db_path)
    conn = dbmod.get_connection(db_path)
    now = time.time()
    conn.execute(
        "INSERT INTO outbound_jobs (job_id, phone, drive_id, call_date,"
        " student_roll, status, created_at, updated_at)"
        " VALUES ('job-bracket', '+91<8439901451>', 'hcltech-get',"
        " '2026-12-03', '2024002', 'dialled', ?, ?)", (now, now))
    conn.commit()
    assert voicebot.find_outbound_job(conn, "08439901451") == (
        "job-bracket", "hcltech-get")
    conn.close()


def test_create_outbound_job_normalises_phone(tmp_path):
    """A bracketed phone is stored clean, so the dedup and the
    lookup both see the same number."""
    db_path = str(tmp_path / "norm.db")
    dbmod.init_db(db_path)
    conn = dbmod.get_connection(db_path)
    job_id = dbmod.create_outbound_job(
        conn, "+91<8439901451>", "hcltech-get", "2026-12-03",
        student_roll="2024002")
    row = conn.execute(
        "SELECT phone FROM outbound_jobs WHERE job_id = ?",
        (job_id,)).fetchone()
    assert row[0] == "+918439901451"
    conn.close()
