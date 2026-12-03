# Placement Drive Assistant – AI-Powered Voice Agent

A bilingual (English and Hindi/Hinglish) phone voice agent for the **MIET, Meerut placement office**. It calls students about upcoming company drives and answers their questions, and it takes inbound calls from students after verifying them.

> **Status: working prototype, not production-ready.** It runs on mock data only and was demonstrated on an Exotel trial account. See [Limitations](#limitations).

![tests](https://img.shields.io/badge/pytest-96%20passing-brightgreen) ![python](https://img.shields.io/badge/python-3.x-blue) ![data](https://img.shields.io/badge/data-mock%20only-lightgrey)

---

## Features

- **Outbound calls** announcing company drives: date, venue, documents and slots.
- **Inbound calls** where the student verifies with **roll number + branch** (both must match before personal details are shared).
- Answers questions on **eligibility, date, venue, CTC, interview rounds and documents** (12 FAQs in English and Hindi).
- **Out-of-scope questions** are declined clearly, with a callback offer.
- **Context memory** for caller, drive and language across the whole call.
- **Rule-based dialogue engine** – deterministic, runs in under 0.1 ms in-process.
- **Barge-in** (needs 300 ms of sustained speech) and silence handling.
- **DTMF keypad fallback** through Exotel, using the same dialogue engine.
- **Traceability:** SQLite stores transcripts, outcomes, timestamps, errors, retries and per-stage latency, exposed through read APIs.

## Architecture

```
Exotel Voicebot (AgentStream)
        │  bidirectional WebSocket · raw PCM, 8 kHz
        ▼
FastAPI service (app/voicebot.py, port 8001, via ngrok)
        │
   Voice Activity Detection  (~700 ms silence, 15 s utterance cap)
        │
   Sarvam Saaras v4 (STT)
        │
   Rule-based dialogue engine (app/dialogue.py)
        │
   Sarvam Bulbul v4-flash (TTS)  ──►  raw PCM back to Exotel for playback
        │
   SQLite call log  ──►  GET /calls, GET /calls/{call_id}
```

- Two greetings are **pre-synthesised at startup**; the first greeting reached the caller in 1.9 s.
- **DTMF fallback** goes through Exotel's keypad flow into the same dialogue engine.
- **Twilio** code exists in the repository but has **never been used for a live call**.
- **Gemini** is optional and is **not used in Version 1**; it is never used for eligibility, dates or CTC.

More detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Outbound engineering

- Trigger: `POST /exotel/outbound`
- `asyncio.Semaphore(5)` limits parallel dialing.
- A SQLite `UNIQUE` constraint blocks duplicate phone + drive + date combinations.
- Failed API dials retry twice, with 5 s and 15 s backoff.
- Unanswered phones are **not** retried.

## Repository structure

```
app/
  voicebot.py        Exotel AgentStream WebSocket service (live voice path)
  twilio_app.py      FastAPI app and Twilio webhooks (fallback; never used live)
  exotel.py          Exotel adapter
  dialogue.py        Rule-based dialogue engine
  verify.py          Roll number + branch verification
  speech.py          Sarvam STT / TTS
  outbound.py        Parallel dialing, deduplication, retries
  db.py              SQLite access
  data_loader.py     Loads mock data
data/
  students.csv       Mock students (fictional)
  drives.csv         Mock placement drives (fictional)
  faq.json           FAQs in English and Hindi
  outbound_list.csv  Example outbound trigger list
  test_mapping.example.json   Template for a local phone mapping
docs/                ARCHITECTURE.md, NGROK_SETUP.md
scripts/             seed_db.py, trigger_outbound.py, load_test.py
static/              simulator.html (browser simulator)
tests/               pytest suite (dialogue, verification, dedup, outbound, Exotel)
.env.example         Environment template (no real keys)
requirements.txt
run.sh
```

## Getting started

```bash
git clone https://github.com/Khushitomar14205/placement-voice-agent.git
cd placement-voice-agent

python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # then fill in keys; the app runs without keys in dry-run mode
python scripts/seed_db.py   # creates the SQLite database from the mock data
```

### Run

```bash
bash run.sh
# or
uvicorn app.twilio_app:app --port 8000
```

- Browser simulator: <http://localhost:8000/simulator>
- Health check: `curl http://localhost:8000/health`
- Live Exotel voice service: `app/voicebot.py` on port 8001 (exposed with ngrok).

### Trigger an outbound campaign (dry run)

```bash
python scripts/trigger_outbound.py --drive-id cognizant-genc
```

### Real phone testing

1. Expose the service: `ngrok http 8000` (use the matching port for the voicebot service).
2. Set `PUBLIC_BASE_URL` in `.env` to the ngrok URL.
3. Configure the webhook / Voicebot URL in Exotel (or Twilio).

Full steps: [`docs/NGROK_SETUP.md`](docs/NGROK_SETUP.md).

## Configuration

Set these in `.env` (git-ignored; copy from `.env.example`):

| Variable | Purpose |
|---|---|
| `EXOTEL_SID`, `EXOTEL_API_KEY`, `EXOTEL_API_TOKEN` | Exotel credentials |
| `EXOTEL_EXOPHONE`, `EXOTEL_APP_ID` | Exotel number and app/flow |
| `SARVAM_API_KEY` | Sarvam STT / TTS |
| `PUBLIC_BASE_URL` | Public (ngrok) URL for webhooks |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` | Twilio fallback (never used live) |
| `GEMINI_API_KEY` | Optional; not used in Version 1 |

**Never commit `.env`.** Only `.env.example` belongs in the repository.

## API

| Endpoint | Description |
|---|---|
| `POST /exotel/outbound` | Trigger outbound drive calls |
| `GET /calls` | List logged calls |
| `GET /calls/{call_id}` | Transcript, outcome, timestamps, errors, retries and per-stage latency for one call |
| `GET /health` | Health check |

## Testing

```bash
python -m pytest -q
```

96 pytest tests pass. Beyond the unit tests, the system was exercised with five real phone calls on 3 December 2026 and an HTTP load simulator.

## Measured results

**Real calls (Calls 1–4, 24 turns, Exotel trial):**

| Metric | Value |
|---|---|
| Median turn latency | 2,243 ms |
| Min / max | 499 ms / 4,389 ms |
| Turns within ≈3 s | 22 of 24 |
| STT (approx.) | 0.4–0.9 s |
| TTS (approx.) | 1.2–2.9 s |
| Dialogue engine | < 0.1 ms |

**HTTP load simulator** (`python scripts/load_test.py --n 100`; no telephony and no Sarvam involved):

| Concurrent users | p50 | p95 |
|---|---:|---:|
| 1 | ~50 ms | – |
| 10 | 291 ms | – |
| 20 | 462 ms | – |
| 50 | ~1.2–1.4 s | ~2.2–2.4 s |
| 100 | 2,632 ms | 4,863 ms |

At N=100: 0 errors, 18.7 turns/s. The measured bottleneck is the SQLite single-writer lock; WAL mode with `synchronous=NORMAL` cut N=100 p95 from about 6.9 s to about 4.4 s in an earlier run. The ≈3 s target holds to around 20 concurrent callers in the simulator.

## Known defects found in testing

Both were found in the evidence calls and fixed in code afterwards.

- **Call 2:** the trigger phone was entered with angle brackets (`+91<…>`), so the outbound lookup failed and the call was treated as inbound.
- **Call 5:** the 8-second silence re-prompt did not fire because incoming audio chunks reset the idle timer.

## Cost

Sarvam: STT ₹0.49/min (billed per second), Bulbul v4-flash TTS ₹2.00 per 1,000 characters. Measured cost is about ₹0.13 per spoken turn, so a 7-turn call is about ₹0.91 (Sarvam only). Exotel telephony charges are additional and not included.

## Security and compliance

- Mock data only: fictional students and drives, no real phone numbers.
- Test calls were made only to a consenting friend on an Exotel-verified number.
- Roll number and branch must both match before personal details are shared.
- No payment information is handled.
- API keys live only in `.env` (git-ignored).
- **Not production-compliant:** no TRAI DLT registration. Real deployment would also need a privacy notice, a do-not-call list and human handover.

## Limitations

- The spoken path is proven only on the Exotel trial, from one laptop behind ngrok.
- Twilio has never been tested live.
- The load test is simulator-only.
- Unanswered calls are not retried.
- Mock data only.

## Roadmap (proposed, not implemented)

- Re-record calls confirming the Call 2 and Call 5 fixes.
- PostgreSQL or an asynchronous log writer to remove the SQLite bottleneck.
- Durable queue with workers and multiple ExoPhones for large outbound campaigns.
- TTS response caching and a circuit breaker that falls back to DTMF when Sarvam is slow.
- Latency monitoring with an alert if p95 exceeds 3 s.
- Full-duplex streaming, human handover and DLT compliance.

## Author

**Khushi Tomar** – Final-year B.Tech CSE (AI & ML), MIET, Meerut
Built for the AIML Hiring Challenge.
