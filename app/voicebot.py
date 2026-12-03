"""Exotel AgentStream Voicebot — the SPOKEN path (bidirectional WebSocket).

This is the spoken upgrade over the DTMF Exotel adapter (app/exotel.py).
It is a separate, standalone FastAPI app on its own port (default 8001)
so it never touches the DTMF code, and it can be tested without a phone.

How it works (Exotel AgentStream / Voicebot Applet, verified from
Exotel docs 2 Dec 2026):
- The Voicebot Applet in the Exotel call flow opens a WebSocket to our
  /stream endpoint. Exotel sends the caller's voice as base64 raw/slin
  16-bit 8 kHz mono PCM chunks (min 3.2 KB / 100 ms, max 100 KB, always
  a multiple of 320 bytes). We send audio back in the same format and
  Exotel plays it to the caller in real time.
- Events: connected, start, media, dtmf, stop, clear, mark.
- Exotel provides NO STT or TTS. We do both with Sarvam AI
  (STT saarika, TTS Bulbul) and run the reply through the SAME
  rule-based dialogue engine (app/dialogue.py) and the SAME SQLite
  call log (app/db.py) as the DTMF / simulator paths — so a spoken
  call appears in the same traceability log. No dialogue logic is
  duplicated here.
- If our server does not respond within 10 s Exotel fails the session;
  max 60 min per call. Latency per turn (STT + dialogue + TTS) is
  measured and logged on every turn for the report.
- Gemini is NOT in this version: rule-based only, so answers stay
  deterministic and latency stays low. (Where Gemini would plug in:
  see docs/VOICEBOT_SETUP.md.)

Honest limitations (do not hide these):
- Sarvam has no streaming STT in the free tier as far as we could
  verify, so we buffer one utterance (energy-based voice-activity
  detection, ~700 ms of silence ends it) and send it as ONE HTTP
  call per utterance. That adds latency vs true streaming; the
  per-turn numbers in the log will show the real cost.
- Sarvam TTS returns MP3; Exotel needs raw PCM. We convert with
  ffmpeg (must be installed on the machine running this server).
- Sarvam's FIRST TTS call of a session is slow (~15 s cold start;
  measured 22 s to first greeting audio on the laptop path) and
  Exotel fails the Voicebot session if the bot does not respond
  within 10 s — so the two fixed greetings are pre-synthesised at
  startup and cached (GREETING_CACHE); speak() serves them from the
  cache, and later turns use live TTS (warm by then, ~2-3 s).
- Without a Sarvam key there is NO spoken reply at all. The stream
  is then closed cleanly with the reason logged — a live caller is
  never left in silence, and the DTMF flow is the fallback.
- SQLite is the same bottleneck as the main app: one writer, WAL on.
  Fine for 5 simultaneous test calls; the 1,000-call plan needs
  Postgres / an async log queue (see docs/ARCHITECTURE.md).

Run:  uvicorn app.voicebot:app --host 0.0.0.0 --port 8001
Env (all optional except the Sarvam key for real speech):
  Sarvam key — lives in the runtime as connector `custom.sarvam`; calls
    go through its helper, never via an env key (see docs/SARVAM_WIRING.md).
  VOICEBOT_TOKEN  — shared token; Exotel puts it in the wss URL as
                    ?token=... and we reject connections without it.
                    If unset, any connection is accepted (dev only).
  VOICEBOT_PORT   — port for the standalone server (default 8001).
"""
import asyncio
import base64
import io
import json
import math
import os
import struct
import time
import wave
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from . import config, db
from .data_loader import find_student_by_phone, load_drives, load_faq, load_students
from .dialogue import CallState, handle_turn, reply
from .speech import sarvam_stt, sarvam_tts

# ---------------------------------------------------------------- constants
SAMPLE_RATE = 8000
FRAME_BYTES = 320                 # 20 ms of 16-bit mono audio at 8 kHz
CHUNK_MIN_BYTES = 3200            # Exotel: min 3.2 KB per media message
CHUNK_MAX_BYTES = 100 * 1024      # Exotel: max 100 KB per media message
SILENCE_END_MS = 700              # silence that ends one utterance
SILENCE_RMS_THRESHOLD = 400       # int16 RMS above this counts as speech
MIN_SPEECH_FRAMES = 15            # < 300 ms of speech is treated as noise
                                  # for barge-in (a reply must not be cut
                                  # by line noise or a short "hmm")
MIN_UTTERANCE_FRAMES = 5          # < 100 ms is treated as noise for a
                                  # whole utterance — but a short "yes"
                                  # (~200 ms) must still reach the
                                  # dialogue, or the call goes silent
                                  # (3 Dec 2026: "yes" to the attendance
                                  # question got no reply at all)
MAX_UTTERANCE_S = 15              # force-process a very long utterance
NO_INPUT_MS = 8000                # no audio after a reply -> re-prompt once
VOICEBOT_TOKEN = os.getenv("VOICEBOT_TOKEN", "")
VOICEBOT_PORT = int(os.getenv("VOICEBOT_PORT", "8001"))

# Pre-synthesised greeting audio: (text, lang) -> raw 8 kHz PCM bytes.
# Filled at startup by _warm_greeting_cache(); speak() serves a
# cached greeting instead of calling TTS, so the first chunk streams
# in <1 s instead of after Sarvam's ~15-22 s cold start. Empty when
# warm-up has not run (or failed): speak() then falls back to live TTS.
GREETING_CACHE = {}

STUDENTS = load_students()
DRIVES = load_drives()
FAQ = load_faq()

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


# ------------------------------------------------------------ test mapping
def load_test_mapping(path=None):
    """Local-only mapping: real verified phone -> mock student_id.

    File: data/test_mapping.json (git-ignored, never committed).
    Format: {"+91XXXXXXXXXX": "S001", ...}; phones match on their
    last 10 digits. Returns {} when absent: the caller is then asked
    for roll + branch by speech, like any other caller.
    See data/test_mapping.example.json for the shape.
    """
    p = Path(path) if path else config.DATA_DIR / "test_mapping.json"
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if not str(k).startswith("_")}
    except Exception:
        return {}


def _digits(phone):
    return "".join(c for c in str(phone or "") if c.isdigit())[-10:]


def resolve_test_caller(phone, students, mapping=None):
    """A verified tester's real phone -> their mock student record."""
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


# ------------------------------------------------------- audio primitives
def _rms(frame_bytes):
    """RMS of one 20 ms frame (160 int16 samples). 0 for empty input."""
    n = len(frame_bytes) // 2
    if n == 0:
        return 0.0
    samples = struct.unpack(f"<{n}h", frame_bytes[: n * 2])
    return math.sqrt(sum(s * s for s in samples) / n)


class VoiceActivityDetector:
    """Energy-based end-of-utterance detection.

    Feed it 320-byte frames. ``utterance_complete()`` is True once the
    caller has spoken and then been silent for SILENCE_END_MS.
    """

    def __init__(self, silence_end_ms=SILENCE_END_MS,
                 threshold=SILENCE_RMS_THRESHOLD):
        self.silence_end_ms = silence_end_ms
        self.threshold = threshold
        self.speech_frames = 0
        self.silence_ms = 0
        self.speech_seen = False

    def feed(self, frame_bytes):
        """Return True if this frame is speech, False if silence."""
        is_speech = _rms(frame_bytes) > self.threshold
        if is_speech:
            self.speech_frames += 1
            self.silence_ms = 0
            self.speech_seen = True
        else:
            self.silence_ms += len(frame_bytes) // 2 // 8  # 20 ms per frame
        return is_speech

    def utterance_complete(self):
        return self.speech_seen and self.silence_ms >= self.silence_end_ms

    def has_enough_speech(self, frames=None):
        """Enough speech frames. Default is the barge-in bar (300 ms);
        pass MIN_UTTERANCE_FRAMES for the lower utterance bar."""
        return self.speech_frames >= (
            frames if frames is not None else MIN_SPEECH_FRAMES)

    def reset(self):
        self.speech_frames = 0
        self.silence_ms = 0
        self.speech_seen = False


def chunk_pcm_for_exotel(pcm_bytes):
    """Split raw PCM into Exotel-compliant media payloads.

    Every chunk is a multiple of 320 bytes, >= 3.2 KB and <= 100 KB.
    The final chunk is zero-padded (silence) up to 3.2 KB so it still
    meets the minimum — padding with silence is inaudible at the end
    of a reply. Returns a list of base64 strings.
    """
    if not pcm_bytes:
        return []
    # Pad to a multiple of 320 bytes.
    pad = (-len(pcm_bytes)) % FRAME_BYTES
    pcm_bytes = pcm_bytes + b"\x00" * pad
    chunks = []
    for i in range(0, len(pcm_bytes), CHUNK_MAX_BYTES):
        piece = pcm_bytes[i: i + CHUNK_MAX_BYTES]
        if len(piece) < CHUNK_MIN_BYTES:
            piece = piece + b"\x00" * (CHUNK_MIN_BYTES - len(piece))
        chunks.append(base64.b64encode(piece).decode("ascii"))
    return chunks


def wav_wrap_pcm(pcm_bytes, sample_rate=SAMPLE_RATE):
    """Wrap raw s16le PCM in a WAV header (what Sarvam STT expects)."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm_bytes)
    return buf.getvalue()


# ------------------------------------------------------------- speech I/O
class SarvamSTTClient:
    """One HTTP call per utterance (Sarvam has no streaming STT in the
    free tier as far as we could verify — see module docstring)."""

    async def transcribe(self, pcm_bytes, language="en"):
        """Return (transcript or None, milliseconds)."""
        t0 = time.time()
        wav_bytes = wav_wrap_pcm(pcm_bytes)
        loop = asyncio.get_running_loop()
        text, _fallback = await loop.run_in_executor(
            None, lambda: sarvam_stt(wav_bytes, language))
        ms = (time.time() - t0) * 1000
        if not text or not str(text).strip():
            return None, ms
        return str(text).strip(), ms


async def _mp3_to_pcm(mp3_bytes):
    """MP3 (Sarvam TTS output) -> raw s16le 8 kHz mono PCM via ffmpeg."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-v", "error", "-i", "pipe:0",
        "-f", "s16le", "-ac", "1", "-ar", str(SAMPLE_RATE), "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE)
    out, err = await proc.communicate(mp3_bytes)
    if proc.returncode != 0 or not out:
        raise RuntimeError(f"ffmpeg mp3->pcm failed: {err.decode()[:200]}")
    return out


class SarvamTTSClient:
    """Text -> raw PCM via Sarvam Bulbul TTS + ffmpeg conversion."""

    async def synthesize(self, text, language="en"):
        """Return (pcm bytes or None, milliseconds)."""
        t0 = time.time()
        loop = asyncio.get_running_loop()
        mp3, _fallback = await loop.run_in_executor(
            None, lambda: sarvam_tts(text, language))
        if mp3 is None:
            return None, (time.time() - t0) * 1000
        try:
            pcm = await _mp3_to_pcm(mp3)
        except Exception:
            return None, (time.time() - t0) * 1000
        return pcm, (time.time() - t0) * 1000


# ------------------------------------------------------------ one call
def _personal_greeting(state, student, drive):
    """Greeting for a caller we already know (test mapping / phone match).

    Outbound: announce the latest drive, then take questions — the
    attendance question comes only at the end of the call, never here.
    Inbound: take the caller's request, do not announce a drive unasked.
    """
    if state.is_outbound:
        if state.language == "hi":
            return (f"Namaste {student['name']}, main MIET placement office se bol raha hoon. "
                    f"{drive['company']} ka drive {drive['date']} ko hai, {drive['venue']} mein, "
                    f"{drive['slot_time']}. Aap eligibility, rounds ya documents ke baare mein pooch sakte hain.")
        return (f"Hello {student['name']}, this is the MIET placement office. "
                f"The {drive['company']} drive is on {drive['date']}, {drive['venue']}, "
                f"{drive['slot_time']}. You can ask me if you are eligible, or about rounds and documents.")
    if state.language == "hi":
        return (f"Namaste {student['name']}, main MIET placement office se bol raha hoon. "
                f"Aap verify ho gaye hain. Main aapki kya madad kar sakta hoon?")
    return (f"Hello {student['name']}, this is the MIET placement office. "
            f"You are verified. How can I help you today?")


def find_outbound_job(conn, phone, window_s=300):
    """The job that dialled this phone number, if the call is outbound.

    The main app marks a job 'dialled' when the Exotel API accepts the
    call, seconds before the phone rings. A 'dialled' job for this
    number, created within the last `window_s` seconds, means the agent
    called the student (outbound). No such job means the student dialled
    in (inbound). Phones match on their last 10 digits.
    Returns (job_id, drive_id) or None. The window is short (5 min)
    and the voicebot marks the job finished when its call ends, so a
    later inbound call is never mistaken for the outbound one (3 Dec
    2026: a 'dialled' job stayed 'dialled' forever, so an inbound call
    minutes after an outbound trigger was announced a drive).
    """
    if conn is None or not phone:
        return None
    try:
        # Match on digits, not on the raw stored phone: a trigger
        # typed as "+91<8439901451>" (angle brackets left in from the
        # command template, real parallel calls 3 Dec 2026) dials
        # fine — the From number is normalised — but the old SQL
        # `substr(phone, -10)` kept the trailing ">" and never
        # matched, so the call was treated as inbound and announced
        # no drive. Compare the last 10 digits on both sides.
        rows = conn.execute(
            "SELECT job_id, drive_id, phone FROM outbound_jobs "
            "WHERE status = 'dialled' AND created_at >= ? "
            "ORDER BY created_at DESC",
            (time.time() - window_s,),
        ).fetchall()
    except Exception:
        return None
    want = _digits(phone)
    if not want:
        return None
    for row in rows:
        if _digits(row[2]) == want:
            return (row[0], row[1])
    return None


class VoicebotCall:
    """State + pipeline for ONE spoken call. One object per connection;
    nothing mutable is shared between calls except the SQLite writer
    (WAL on, same as the main app)."""

    def __init__(self, call_id, phone, send_json, stt_client, tts_client,
                 db_path=None, phone_to=""):
        self.call_id = call_id
        self.phone = phone
        # The other end of the call (Exotel start event: from = caller,
        # to = called). On an outbound call from = the ExoPhone and to =
        # the student's number; inbound is the other way round. The
        # student's number is whichever of the two matches a job or a
        # student record — the ExoPhone matches neither.
        self.phone_to = phone_to
        self.send_json = send_json          # async callable: event dict -> None
        self.stt = stt_client
        self.tts = tts_client
        self.db_path = db_path
        self.conn = db.get_connection(db_path)
        self.state = CallState(call_id, drive_id=DRIVES[0]["drive_id"])
        self.vad = VoiceActivityDetector()
        self.buffer = bytearray()           # PCM of the current utterance
        self.buffer_seconds = 0.0
        self.speaking = False               # a reply is streaming out
        self.interrupted = False
        self.interrupted_turns = 0
        self.empty_stt_count = 0
        self.reprompted_silence = False
        self.last_activity = time.time()
        self.ended = False
        self.outcome = "in_progress"
        self.dtmf_stage = "roll"            # DTMF backup: roll -> branch -> menu
        self.dtmf_roll = None
        self.stream_id = None
        # Set when the call must end (goodbye / decline / callback /
        # TTS failure / silence). The endpoint loop watches this and
        # closes the WebSocket; replies themselves run as background
        # tasks so the loop keeps reading media events (barge-in).
        self.end_event = asyncio.Event()
        self.end_reason = None
        self._speak_task = None
        # Terminal outcome decided by the last reply, set before the
        # drain sleep: if the caller hangs up while the final audio is
        # still playing, stop() must record THIS outcome (a decline
        # must stay a decline, never become "completed").
        self.pending_outcome = None
        # The outbound job this call belongs to (set in start() when a
        # 'dialled' job matches the number). Marked finished in
        # _finalise so a later inbound call is not mistaken for it.
        self.job_id = None

    # -- DB helpers ------------------------------------------------------
    def _log_call(self, student_roll=None, language=None):
        db.log_call(self.conn, self.call_id, channel="exotel-voicebot",
                    phone=self.phone, student_roll=student_roll,
                    language=language, outcome="in_progress")

    def _finalise(self, outcome, error=None):
        if self.ended:
            return
        self.ended = True
        self.outcome = outcome
        if self.interrupted_turns and not error:
            error = f"interrupted_turns={self.interrupted_turns}"
        db.update_call(self.conn, self.call_id, outcome=outcome, error=error)
        if self.job_id:
            # The outbound call is over: the job is done, so a later
            # inbound call from the same number is not mistaken for an
            # outbound one. A decline is recorded as declined (never
            # re-dialled); anything else is completed.
            try:
                db.update_job(self.conn, self.job_id,
                              status="declined" if outcome == "declined"
                              else "completed")
            except Exception:
                pass
        try:
            self.conn.close()
        except Exception:
            pass

    # -- audio out -------------------------------------------------------
    async def speak(self, text, language=None):
        """Synthesise text and stream it as Exotel media events.

        Returns (status, tts_ms) where status is "done" (whole reply
        sent), "interrupted" (caller barged in) or "failed" (no TTS
        audio could be produced). Runs as a background task: the
        endpoint keeps reading media events while this streams.
        """
        lang = language or self.state.language
        cached = GREETING_CACHE.get((text, lang))
        if cached is not None:
            # Pre-synthesised greeting: stream it at once, no TTS call.
            pcm, tts_ms = cached, 0.0
        else:
            pcm, tts_ms = await self.tts.synthesize(text, lang)
        if pcm is None:
            return "failed", tts_ms
        self.speaking = True
        self.interrupted = False
        try:
            for payload in chunk_pcm_for_exotel(pcm):
                if self.interrupted:
                    self.interrupted_turns += 1
                    return "interrupted", tts_ms
                await self.send_json({
                    "event": "media",
                    "streamSid": self.stream_id,
                    "media": {"payload": payload},
                })
                # Pace the chunks roughly in real time so a fast local
                # server does not dump a whole reply in one burst and
                # trip Exotel's chunk-size / timing handling. Sleep in
                # short slices so a barge-in is noticed within ~50 ms
                # instead of only at the next chunk boundary.
                remaining = len(base64.b64decode(payload)) / 2 / SAMPLE_RATE
                while remaining > 0:
                    if self.interrupted:
                        self.interrupted_turns += 1
                        return "interrupted", tts_ms
                    step = min(0.05, remaining)
                    await asyncio.sleep(step)
                    remaining -= step
            return "done", tts_ms
        finally:
            self.speaking = False

    async def _speak_turn(self, text, language=None, intent=None,
                          turn_no=None, stt_ms=0.0, dialogue_ms=0.0,
                          greeting=False):
        """Speak one reply in the background, then close the call if
        the reply was terminal. Patches the turn's tts_ms/total_ms."""
        status, tts_ms = await self.speak(text, language)
        if turn_no is not None:
            try:
                self.conn.execute(
                    "UPDATE turns SET tts_ms = ?, total_ms = ? "
                    "WHERE call_id = ? AND turn_no = ?",
                    (tts_ms, stt_ms + dialogue_ms + tts_ms,
                     self.call_id, turn_no))
                self.conn.commit()
            except Exception:
                pass
        if status == "interrupted":
            return  # the interrupting utterance is being buffered already
        if status == "failed":
            # No TTS audio: never leave a live caller in silence — end
            # cleanly and log the reason. The DTMF flow is the fallback.
            self._finalise("failed", error="tts_unavailable")
            self.end_reason = "tts_unavailable"
            self.end_event.set()
            return
        if greeting:
            return
        if intent == "goodbye":
            self.pending_outcome = "completed"
            # Let the last audio finish playing before the socket
            # closes, or a short final reply ("Great, see you...") is
            # cut off and the caller hears nothing (3 Dec 2026).
            await asyncio.sleep(1.5)
            self._finalise("completed")
            self.end_reason = "goodbye"
            self.end_event.set()
        elif self.state.callback_requested:
            self.pending_outcome = "callback_requested"
            await asyncio.sleep(1.5)
            self._finalise("callback_requested")
            self.end_reason = "callback_requested"
            self.end_event.set()
        elif intent == "declined":
            self.pending_outcome = "declined"
            await asyncio.sleep(1.5)
            self._finalise("declined")
            self.end_reason = "declined"
            self.end_event.set()

    async def _speak_sequence(self, texts, outcome, error=None):
        """Speak several prompts in order (re-prompt, then goodbye),
        then finalise with the given outcome."""
        self.pending_outcome = outcome
        for text in texts:
            status, _ms = await self.speak(text)
            if status != "done":
                if status == "failed":
                    self._finalise("failed", error="tts_unavailable")
                    self.end_reason = "tts_unavailable"
                    self.end_event.set()
                return  # interrupted: the new utterance takes over
        self._finalise(outcome, error=error)
        self.end_reason = outcome
        self.end_event.set()

    # -- dialogue --------------------------------------------------------
    async def _process_text(self, text, stt_ms=0.0):
        """One user turn (transcribed speech OR DTMF digits translated
        to text) through the shared dialogue engine, then spoken back.

        The reply streams as a background task so the endpoint keeps
        reading media events (barge-in); this method returns as soon
        as the reply is queued."""
        t0 = time.time()
        agent_text, intent, lang = handle_turn(
            self.state, text, STUDENTS, DRIVES, FAQ)
        dialogue_ms = (time.time() - t0) * 1000
        total_ms = stt_ms + dialogue_ms
        db.log_turn(self.conn, self.call_id, self.state.turn_no, text,
                    agent_text, lang, intent, stt_ms=stt_ms,
                    dialogue_ms=dialogue_ms, total_ms=total_ms)
        self.last_activity = time.time()
        self.empty_stt_count = 0
        self.reprompted_silence = False
        self._speak_task = asyncio.create_task(
            self._speak_turn(agent_text, lang, intent,
                             turn_no=self.state.turn_no,
                             stt_ms=stt_ms, dialogue_ms=dialogue_ms))
        return agent_text, intent, lang

    async def _process_utterance(self):
        """STT -> dialogue -> TTS for the buffered utterance."""
        pcm = bytes(self.buffer)
        self.buffer = bytearray()
        self.buffer_seconds = 0.0
        self.vad.reset()
        if not pcm:
            return
        # If the caller barged in, wait briefly for the interrupted
        # reply to stop streaming before starting the new turn.
        if self._speak_task is not None and not self._speak_task.done():
            try:
                await asyncio.wait_for(
                    asyncio.shield(self._speak_task), timeout=2.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                pass
        text, stt_ms = await self.stt.transcribe(pcm, self.state.language)
        if text is None:
            self.empty_stt_count += 1
            if self.empty_stt_count == 1:
                # Re-prompt once, then give the caller another chance.
                self._speak_task = asyncio.create_task(
                    self._speak_turn(reply("fallback", self.state.language)))
                return
            # Second empty result: offer a callback and end gracefully.
            self._speak_task = asyncio.create_task(
                self._speak_sequence(
                    [reply("callback_offer", self.state.language),
                     reply("goodbye", self.state.language)],
                    outcome="callback_requested"))
            return
        await self._process_text(text, stt_ms=stt_ms)

    async def _on_dtmf_backup(self, digits):
        """DTMF digits as a backup input during a spoken call.

        Unverified caller: 7 digits = roll, then 1 digit = branch.
        Verified caller: one digit = the same menu as the DTMF path.
        """
        digits = (digits or "").strip()
        if not digits:
            return
        self.last_activity = time.time()
        if not self.state.verified:
            if self.dtmf_stage == "roll" and len(digits) == 7 and digits.isdigit():
                self.dtmf_roll = digits
                self.dtmf_stage = "branch"
                self._speak_task = asyncio.create_task(
                    self._speak_turn(
                        "Press 1 for CSE AI ML, 2 for CSE, 3 for IT, 4 for ECE."
                        if self.state.language == "en" else
                        "CSE AI ML ke liye 1, CSE ke liye 2, IT ke liye 3, ECE ke liye 4 dabayein."))
                return
            if self.dtmf_stage == "branch" and digits in BRANCH_DIGITS:
                branch = BRANCH_DIGITS[digits]
                self.dtmf_stage = "menu"
                await self._process_text(
                    f"roll {self.dtmf_roll or ''} branch {branch}")
                return
            self._speak_task = asyncio.create_task(
                self._speak_turn(reply("verify_prompt", self.state.language)))
            return
        question = MENU_DIGITS.get(digits)
        if question is None:
            self._speak_task = asyncio.create_task(
                self._speak_turn(reply("fallback", self.state.language)))
            return
        await self._process_text(question)

    # -- call lifecycle --------------------------------------------------
    async def start(self, start_event):
        """Handle the `start` event: create the call record, identify
        the caller, and speak the first greeting."""
        self.stream_id = start_event.get("streamSid") or start_event.get("stream_sid")
        # Outbound or inbound? Try BOTH numbers from the start event
        # against the outbound_jobs table and the student list: on an
        # outbound call `to` is the student's number (a 'dialled' job
        # for it, created in the last 15 minutes, means the agent
        # called); on an inbound call `from` is. The ExoPhone matches
        # neither, so checking both is safe.
        numbers = [n for n in (self.phone, self.phone_to) if n]
        for number in numbers:
            found = find_outbound_job(self.conn, number)
            if found:
                self.job_id, self.state.drive_id = found
                self.state.is_outbound = True
                self.phone = number
                break
        student = None
        for number in numbers:
            student = resolve_test_caller(number, STUDENTS)
            if student is None:
                student = find_student_by_phone(STUDENTS, number)
            if student is not None:
                self.phone = number
                break
        if student is not None:
            self.state.verified = True
            self.state.student = student
            self.state.language = student.get("language_pref") or "en"
            self.dtmf_stage = "menu"
            self._log_call(student_roll=student["roll_no"],
                           language=self.state.language)
            drive = next((d for d in DRIVES if d["drive_id"] == self.state.drive_id), DRIVES[0])
            greeting = _personal_greeting(
                self.state, student, drive)
        else:
            self._log_call()
            greeting = reply("greeting", "en")
        # Greeting streams as a background task so the endpoint keeps
        # reading events; a TTS failure is handled inside _speak_turn
        # (clean close + logged reason, never silence). Mark it spoken
        # so a caller "Hello." is not greeted with the same sentence
        # a second time (real call, 3 Dec 2026).
        self.state.greeting_spoken = True
        self._speak_task = asyncio.create_task(
            self._speak_turn(greeting, greeting=True))

    async def on_media(self, payload_b64):
        """One incoming audio chunk: buffer it, watch for barge-in and
        for the end of the utterance.

        The idle timer (`last_activity`, used by `check_idle` for the
        silence re-prompt) moves ONLY on speech frames. Exotel streams
        audio continuously, so refreshing it on every chunk — silence
        included — meant the 8 s silence re-prompt never fired on a
        live call (real silence call, 3 Dec 2026: 60 s, 0 turns, no
        re-prompt)."""
        try:
            pcm = base64.b64decode(payload_b64)
        except Exception:
            return
        if self.speaking:
            # Barge-in ONLY on sustained real speech. The old code cut
            # the reply off on ANY incoming chunk — line noise, echo,
            # or a short "hmm" killed answers mid-sentence (first real
            # calls, 2 Dec 2026: interrupted_turns 6-11 per call). Feed
            # the frames through the VAD and interrupt only once it has
            # seen enough speech (same 300 ms bar as a real utterance).
            heard_speech = False
            for i in range(0, len(pcm), FRAME_BYTES):
                if self.vad.feed(pcm[i: i + FRAME_BYTES]):
                    heard_speech = True
            if heard_speech:
                self.last_activity = time.time()
            self.buffer.extend(pcm)
            self.buffer_seconds += len(pcm) / 2 / SAMPLE_RATE
            # While no speech has been seen, old noise is useless —
            # keep only the last ~2 s so a long reply cannot fill the
            # buffer with noise. Once speech starts, keep everything.
            while self.buffer_seconds > 2.0 and not self.vad.speech_seen:
                drop = min(len(self.buffer), FRAME_BYTES)
                del self.buffer[:drop]
                self.buffer_seconds -= drop / 2 / SAMPLE_RATE
            if self.vad.has_enough_speech():
                self.interrupted = True
            return
        if len(pcm) % FRAME_BYTES:
            pcm = pcm[: len(pcm) - (len(pcm) % FRAME_BYTES)]
        self.buffer.extend(pcm)
        self.buffer_seconds += len(pcm) / 2 / SAMPLE_RATE
        heard_speech = False
        for i in range(0, len(pcm), FRAME_BYTES):
            if self.vad.feed(pcm[i: i + FRAME_BYTES]):
                heard_speech = True
        if heard_speech:
            self.last_activity = time.time()
        if self.vad.utterance_complete():
            # Short answers ("yes", "no") count: the utterance bar is
            # 100 ms, not the 300 ms barge-in bar.
            if self.vad.has_enough_speech(MIN_UTTERANCE_FRAMES):
                await self._process_utterance()
            else:
                # Noise blip, not speech: drop it and keep listening.
                self.buffer = bytearray()
                self.buffer_seconds = 0.0
                self.vad.reset()
        elif self.buffer_seconds >= MAX_UTTERANCE_S:
            await self._process_utterance()

    async def check_idle(self):
        """Called when no event arrives for ~1 s. Silence after a reply
        gets one re-prompt, then a graceful goodbye (never a silent
        hang-up)."""
        if self.ended or self.speaking:
            return
        idle_ms = (time.time() - self.last_activity) * 1000
        if idle_ms < NO_INPUT_MS:
            return
        if not self.reprompted_silence:
            self.reprompted_silence = True
            self.last_activity = time.time()
            self._speak_task = asyncio.create_task(
                self._speak_turn(reply("silence", self.state.language)))
            return
        self._speak_task = asyncio.create_task(
            self._speak_sequence([reply("goodbye", self.state.language)],
                                 outcome="failed", error="caller_silent"))

    async def stop(self):
        """Exotel `stop` / `clear`: normal hang-up after the call."""
        if self.ended:
            return
        turns = self.state.turn_no
        self._finalise(self.pending_outcome
                       or ("completed" if turns > 0 else "no_answer"))


# ------------------------------------------------------------ FastAPI app
app = FastAPI(title="Placement Voice Agent — Exotel Voicebot (spoken)")
ACTIVE_CALLS = {}   # call_id -> VoicebotCall (for /health only)


def _event_payload(event):
    """Media payload, accepting Exotel's shape and the common variant."""
    media = event.get("media") or {}
    if isinstance(media, dict):
        return media.get("payload")
    return event.get("payload")


def _event_field(event, *names):
    """First matching field, top level or inside the nested `start`
    object. Exotel nests call context in `start` (start.call_sid,
    start.from, start.to — see the AgentStream protocol docs); the
    top-level CallSid/CallFrom we assumed do NOT exist, so on real
    calls the phone was "" and the call id was locally generated —
    which is why the outbound job was never matched (3 Dec 2026)."""
    for n in names:
        if event.get(n) not in (None, ""):
            return event[n]
    start = event.get("start")
    if isinstance(start, dict):
        for n in names:
            if start.get(n) not in (None, ""):
                return start[n]
    return ""


@app.get("/health")
async def health():
    return {"status": "ok", "service": "exotel-voicebot",
            "sarvam_configured": config.SARVAM_CONFIGURED,
            "greeting_cached": sorted({lang for (_t, lang) in GREETING_CACHE}),
            "active_calls": len(ACTIVE_CALLS)}


async def _warm_greeting_cache():
    """Pre-synthesise the two fixed greetings at startup (background).

    Sarvam's first TTS call of a session takes ~15 s (measured 22 s
    to first greeting audio on the laptop path) and Exotel fails the
    session after 10 s of silence — so a live-synthesised greeting
    can never reach a real caller in time. The first call here also
    warms Sarvam, so later live turns are fast (~2-3 s). Failures
    leave the cache empty and speak() falls back to live TTS.
    """
    if not config.SARVAM_CONFIGURED:
        return
    client = SarvamTTSClient()
    for lang in ("en", "hi"):
        try:
            text = reply("greeting", lang)
            pcm, _ms = await client.synthesize(text, lang)
            if pcm:
                GREETING_CACHE[(text, lang)] = pcm
        except Exception:
            continue


@app.on_event("startup")
async def _startup_warm_cache():
    asyncio.create_task(_warm_greeting_cache())


@app.post("/voicebot/passthru")
@app.get("/voicebot/passthru")
async def voicebot_passthru(request: Request):
    """Passthru target for the Voicebot flow: Exotel calls this URL
    after the Voicebot applet (recording URL when Record is on).
    Exotel sends a GET here, so both methods are accepted; data is
    read from query params, form or JSON. This endpoint exists —
    unlike a generic /exotel/passthru, which does not exist in this repo."""
    data = dict(request.query_params)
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
    call_id = data.get("CallSid") or data.get("call_id") or ""
    recording_url = data.get("RecordingUrl") or data.get("RecordingURL") or None
    status = (data.get("CallStatus") or data.get("Status") or "").lower()
    mapping = {"completed": "completed", "failed": "failed",
               "no-answer": "no_answer", "busy": "no_answer",
               "canceled": "failed", "cancelled": "failed"}
    if call_id:
        # Same DB as the stream endpoint (app.state.db_path in tests,
        # the default path in production) — a bare get_connection()
        # here used to write to the default DB even in tests.
        db_path = getattr(request.app.state, "db_path", None)
        conn = db.get_connection(db_path)
        try:
            # Only a recognised status touches the outcome: an
            # unrecognised one must NOT overwrite what the voicebot
            # itself logged (an unknown status used to default to
            # "completed" and rewrite e.g. a "no_answer" — real call,
            # 3 Dec 2026). The recording URL is saved whenever present.
            db.update_call(conn, call_id,
                           outcome=mapping.get(status),
                           recording_url=recording_url)
        finally:
            conn.close()
    return JSONResponse({"ok": True, "status": status,
                         "recording_url": recording_url})


@app.websocket("/stream")
async def stream_endpoint(websocket: WebSocket):
    # Shared-token auth: if VOICEBOT_TOKEN is set, Exotel must send it
    # as ?token=... in the wss URL. Unset token = dev only, documented.
    token = websocket.query_params.get("token", "")
    if VOICEBOT_TOKEN and token != VOICEBOT_TOKEN:
        # No token value is ever logged: it is a shared secret.
        print("voicebot: rejected wss connection (missing/wrong token)")
        await websocket.close(code=4403)
        return
    await websocket.accept()
    stt_client = getattr(websocket.app.state, "stt_client", None)
    tts_client = getattr(websocket.app.state, "tts_client", None)
    if stt_client is None:
        stt_client = SarvamSTTClient() if config.SARVAM_CONFIGURED else None
    if tts_client is None:
        tts_client = SarvamTTSClient() if config.SARVAM_CONFIGURED else None
    db_path = getattr(websocket.app.state, "db_path", None)
    call = None
    try:
        while True:
            if call is not None and call.end_event.is_set():
                break
            try:
                event = await asyncio.wait_for(websocket.receive_json(), timeout=1.0)
            except asyncio.TimeoutError:
                if call is not None:
                    await call.check_idle()
                continue
            if not isinstance(event, dict):
                continue
            kind = str(event.get("event", "")).lower()
            if kind == "connected":
                continue
            if kind == "start":
                if call is not None:
                    continue
                call_id = (_event_field(event, "CallSid", "callSid", "call_sid", "call_id")
                           or db.new_call_id("vb"))
                phone = _event_field(event, "CallFrom", "from", "From",
                                     "caller", "CallFromNumber")
                phone_to = _event_field(event, "CallTo", "to", "To",
                                        "called", "CallToNumber")
                if stt_client is None or tts_client is None:
                    # No Sarvam: no spoken reply is possible. Log it
                    # and close cleanly — never leave a live caller in
                    # silence. The DTMF flow is the fallback.
                    conn = db.get_connection(db_path)
                    try:
                        db.log_call(conn, call_id, channel="exotel-voicebot",
                                    phone=phone, outcome="in_progress")
                        db.update_call(
                            conn, call_id, outcome="failed",
                            error="sarvam_not_configured: no STT/TTS, stream closed cleanly")
                    finally:
                        conn.close()
                    await websocket.close(code=1011)
                    return
                call = VoicebotCall(call_id, phone, websocket.send_json,
                                    stt_client, tts_client, db_path=db_path,
                                    phone_to=phone_to)
                ACTIVE_CALLS[call_id] = call
                await call.start(event)
                continue
            if call is None:
                # Media before start: create the call from the event.
                call_id = db.new_call_id("vb")
                call = VoicebotCall(call_id, "", websocket.send_json,
                                    stt_client or SarvamSTTClient(),
                                    tts_client or SarvamTTSClient(),
                                    db_path=db_path)
                ACTIVE_CALLS[call_id] = call
                call._log_call()
            if kind == "media":
                payload = _event_payload(event)
                if payload:
                    await call.on_media(payload)
            elif kind == "dtmf":
                digits = _event_field(event, "digits", "Digits",
                                      "dtmf", "digit")
                media = event.get("media") or {}
                if not digits and isinstance(media, dict):
                    digits = str(media.get("digits", "") or "")
                await call._on_dtmf_backup(digits)
            elif kind in ("stop", "clear"):
                await call.stop()
                break
            elif kind == "mark":
                continue
    except WebSocketDisconnect:
        pass
    finally:
        if call is not None:
            ACTIVE_CALLS.pop(call.call_id, None)
            if not call.ended:
                await call.stop()
        try:
            await websocket.close()
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.voicebot:app", host="0.0.0.0", port=VOICEBOT_PORT)
