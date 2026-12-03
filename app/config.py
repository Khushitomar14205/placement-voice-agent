"""Config: read only from environment / .env. No secrets are hard-coded.

Every key is optional. With no keys set the app still works:
simulator + rule-based dialogue + Twilio <Say> fallback run fine.
Real phone calls need TWILIO_* + a public URL (ngrok). See README.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
AUDIO_DIR = BASE_DIR / "static" / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER", "")
# SARVAM_API_KEY is read by app/speech.py (direct-key path) on a machine
# without the connector helper, e.g. the student's laptop: put the key in
# .env there (git-ignored, never committed). On this machine the key lives
# in the runtime as connector `custom.sarvam` and must never be written
# into any file, including .env.
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "data" / "placement.db"))
OUTBOUND_CONCURRENCY = int(os.getenv("OUTBOUND_CONCURRENCY", "5"))

# Exotel (India trial). API host is api.in.exotel.com for India accounts.
# Auth is HTTP Basic: API Key as username, API Token as password.
EXOTEL_SID = os.getenv("EXOTEL_SID", "")
EXOTEL_API_KEY = os.getenv("EXOTEL_API_KEY", "")
EXOTEL_API_TOKEN = os.getenv("EXOTEL_API_TOKEN", "")
EXOTEL_EXOPHONE = os.getenv("EXOTEL_EXOPHONE", "")
EXOTEL_APP_ID = os.getenv("EXOTEL_APP_ID", "")
# Flow URL used as the `Url` of an outbound Exotel call. Copy the exact
# value from App Bazaar -> your flow -> Flow settings if it differs;
# otherwise it is built from SID + APP_ID in app/exotel.py.
EXOTEL_FLOW_URL = os.getenv("EXOTEL_FLOW_URL", "")
# India host by default. If the account lives on the other cluster
# (401 even with correct keys after a restart), set this in .env to
# https://api.exotel.com and restart the main app.
EXOTEL_API_BASE = os.getenv("EXOTEL_API_BASE", "https://api.in.exotel.com")

# Twilio trial: only verified numbers can be called. With no SID/token
# the outbound trigger runs in dry-run mode and never dials.
TWILIO_CONFIGURED = bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_PHONE_NUMBER)
EXOTEL_CONFIGURED = bool(EXOTEL_SID and EXOTEL_API_KEY and EXOTEL_API_TOKEN and EXOTEL_EXOPHONE)
GEMINI_CONFIGURED = bool(GEMINI_API_KEY)

# Sarvam: SARVAM_CONFIGURED is lazy (module __getattr__ below), not a
# plain bool, so importing this module never makes a network call. The
# first access runs ONE `sarvam.py check` probe (a minimal real TTS
# call, ~2 s warm, ~15 s cold) and caches the result. Tests that inject
# fake speech clients never touch it.
import subprocess as _subprocess
import sys as _sys

SARVAM_HELPER = Path(os.getenv(
    "SARVAM_HELPER_PATH",
    str(BASE_DIR.parent / "custom-connectors" / "custom.sarvam" / "bin" / "sarvam.py"),
))
_sarvam_probe_cache = None


def _probe_sarvam():
    global _sarvam_probe_cache
    if _sarvam_probe_cache is None:
        _sarvam_probe_cache = False
        try:
            if SARVAM_HELPER.exists():
                proc = _subprocess.run(
                    [_sys.executable, str(SARVAM_HELPER), "check"],
                    capture_output=True, timeout=120)
                _sarvam_probe_cache = (proc.returncode == 0)
            elif SARVAM_API_KEY:
                # Laptop path: one minimal direct TTS call proves the key.
                from .speech import _direct_tts_raw
                _sarvam_probe_cache = _direct_tts_raw("Namaste", "en-IN") is not None
        except Exception:
            _sarvam_probe_cache = False
    return _sarvam_probe_cache


def __getattr__(name):
    if name == "SARVAM_CONFIGURED":
        return _probe_sarvam()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
