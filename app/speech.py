"""Sarvam AI speech wrappers — with a fast fallback, always.

Rule: a call must NEVER go silent. If Sarvam is slow, errors, or has
no key, we return (None, True) and the caller uses Twilio <Say> (or
closes the voicebot stream cleanly) instead. The caller, not this
module, decides the fallback.

Auth — two paths, helper first, direct key second:
1. On this machine the Sarvam key lives in the runtime as connector
   `custom.sarvam` and must never be read, printed, pasted or written
   into any file, including .env. Every Sarvam call goes through the
   connector helper `bin/sarvam.py`, which fetches a surrogate
   credential and places it in the `api-subscription-key` header.
   A request that skips the helper goes out unauthenticated.
2. On any other machine (e.g. the student's laptop) set
   SARVAM_API_KEY in .env instead; the same TTS/STT calls are made
   directly to api.sarvam.ai with that key in the header. .env is
   git-ignored and the key must never be committed or pasted in chat.

Verified 2 Dec 2026: TTS Bulbul v4-flash ~2.2 s warm, STT Saaras v4
~1.7-2.1 s. See docs/SARVAM_WIRING.md.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path

# Helper location: ~/workspace/custom-connectors/custom.sarvam/bin/sarvam.py
# (repo root is ~/workspace/placement-voice-agent). Override with env.
_REPO_ROOT = Path(__file__).resolve().parent.parent
SARVAM_HELPER = Path(os.getenv(
    "SARVAM_HELPER_PATH",
    str(_REPO_ROOT.parent / "custom-connectors" / "custom.sarvam" / "bin" / "sarvam.py"),
))

TTS_MODEL = "bulbul:v4-flash"
TTS_SPEAKER = "shubh_enhi_ads"
STT_MODEL = "saaras:v4"
# Subprocess timeout: measured warm TTS is ~2.2 s, cold first call ~15 s.
# The helper itself times out at 60 s (TTS) / 120 s (STT).
HELPER_TIMEOUT_S = 30


def _run_helper(args, timeout=HELPER_TIMEOUT_S):
    """Run the connector helper. Returns the parsed stdout JSON dict,
    or None on any failure (missing helper, non-zero exit, bad JSON)."""
    if not SARVAM_HELPER.exists():
        return None
    try:
        proc = subprocess.run(
            [sys.executable, str(SARVAM_HELPER)] + args,
            capture_output=True, timeout=timeout)
        if proc.returncode != 0:
            return None
        data = json.loads(proc.stdout.decode("utf-8", "replace"))
        return data if isinstance(data, dict) and data.get("ok") else None
    except Exception:
        return None


# --- Direct-key path (laptop / any machine without the connector) ---
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"


def _direct_key():
    """SARVAM_API_KEY from the environment (.env). Empty on this
    machine, where the connector helper is the only path."""
    return os.getenv("SARVAM_API_KEY", "").strip()


def _direct_tts_raw(text, lang_code):
    """One direct TTS call. Returns WAV bytes or None. Never logs the key."""
    key = _direct_key()
    if not key:
        return None
    body = {
        "text": text,
        "language_code": lang_code,
        "model": TTS_MODEL,
        "speaker": TTS_SPEAKER,
        "speech_sample_rate": 16000,
        "output_audio_codec": "wav",
    }
    req = urllib.request.Request(
        SARVAM_TTS_URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json",
                 "api-subscription-key": key})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return None
    audios = payload.get("audios") or []
    if not audios:
        return None
    try:
        return base64.b64decode(audios[0])
    except Exception:
        return None


def _direct_stt_raw(audio_bytes, lang_code):
    """One direct STT call. Returns the transcript text or None."""
    key = _direct_key()
    if not key:
        return None
    boundary = uuid.uuid4().hex
    parts = []
    for name, value in {"model": STT_MODEL, "language_code": lang_code,
                        "mode": "transcribe"}.items():
        parts.append(f"--{boundary}\r\n"
                     f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                     f"{value}\r\n".encode("utf-8"))
    parts.append(f"--{boundary}\r\n"
                 'Content-Disposition: form-data; name="file"; '
                 'filename="audio.wav"\r\n'
                 "Content-Type: audio/wav\r\n\r\n".encode("utf-8"))
    parts.append(audio_bytes)
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    req = urllib.request.Request(
        SARVAM_STT_URL, data=b"".join(parts), method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                 "api-subscription-key": key})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return None
    transcript = payload.get("transcript")
    if not transcript or not str(transcript).strip():
        return None
    return str(transcript).strip()


def sarvam_tts(text, language="en", target_language_code=None):
    """Text -> WAV bytes (16 kHz mono). Returns (audio_bytes or None,
    used_fallback bool)."""
    lang_code = target_language_code or ("hi-IN" if language == "hi" else "en-IN")
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            out_path = tmp.name
        try:
            data = _run_helper([
                "tts", "--text", text, "--lang", lang_code,
                "--model", TTS_MODEL, "--speaker", TTS_SPEAKER,
                "--sample-rate", "16000", "--codec", "wav",
                "--out", out_path,
            ])
            if data is not None:
                audio = Path(out_path).read_bytes()
                return (audio, False) if audio else (None, True)
            # Helper missing/failed: direct-key path (laptop).
            audio = _direct_tts_raw(text, lang_code)
            return (audio, False) if audio else (None, True)
        finally:
            try:
                os.unlink(out_path)
            except OSError:
                pass
    except Exception:
        return None, True


def sarvam_stt(audio_bytes, language="en"):
    """Audio bytes (WAV) -> transcript text.
    Returns (text or None, used_fallback)."""
    lang_code = "hi-IN" if language == "hi" else "en-IN"
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            in_path = tmp.name
        try:
            data = _run_helper([
                "stt", "--file", in_path, "--lang", lang_code,
                "--model", STT_MODEL, "--mode", "transcribe",
            ])
            if data is not None:
                transcript = data.get("transcript")
                if transcript and str(transcript).strip():
                    return str(transcript).strip(), False
            # Helper missing/failed: direct-key path (laptop).
            transcript = _direct_stt_raw(audio_bytes, lang_code)
            return (transcript, False) if transcript else (None, True)
        finally:
            try:
                os.unlink(in_path)
            except OSError:
                pass
    except Exception:
        return None, True


def twilio_say_xml(text, language="en"):
    """Fallback voice when Sarvam TTS is unavailable: Twilio's own <Say>."""
    voice = "Polly.Aditi" if language == "hi" else "Polly.Joanna"
    lang = "hi-IN" if language == "hi" else "en-IN"
    safe = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    return f'<Say voice="{voice}" language="{lang}">{safe}</Say>'
