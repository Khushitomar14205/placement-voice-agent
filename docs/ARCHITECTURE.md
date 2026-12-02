# Architecture — Placement Drive Assistant (MOCK data)

## Diagram

```mermaid
flowchart LR
    Student["Student phone\n(verified number, Twilio trial)"] --> Twilio["Twilio Voice\n<Gather speech>"]
    Twilio --> API["FastAPI app\napp/twilio_app.py\n/voice/inbound /voice/turn"]
    API --> Dialogue["Rule-based dialogue\napp/dialogue.py\n<intent, eligibility, verify>"]
    Dialogue --> Data["Mock data\nstudents.csv / drives.csv / faq.json"]
    Dialogue --> Gemini["Gemini free tier\nOPTIONAL, 2.5 s timeout\nfallback = rule-based reply"]
    API --> TTS["Sarvam Bulbul TTS\napp/speech.py\nmp3 in static/audio/"]
    TTS --> Twilio
    API --> DB[("SQLite\ncalls / turns / outbound_jobs\nstage timestamps + latencies")]
    Trigger["POST /trigger/outbound\nor scripts/trigger_outbound.py"] --> Outbound["app/outbound.py\nSemaphore(5), dedup, retries x2"]
    Outbound --> Twilio
    Outbound --> DB
    Browser["Simulator page\n/static/simulator.html"] --> API
```

## Components

| Component | File | What it does | If it fails |
|---|---|---|---|
| Webhooks + API | `app/twilio_app.py` | Twilio voice turns, simulator API, call-log API, outbound trigger | Returns a `<Say>` apology + callback offer, never silence |
| Dialogue | `app/dialogue.py` | Language detect, verification, intent, eligibility, FAQ, out-of-scope | Rule-based only — no network, so it cannot fail this way |
| Verification | `app/verify.py` | Roll no. + branch must both match | No personal details are shared |
| Speech | `app/speech.py` | Sarvam STT/TTS wrappers, 2 s TTS timeout | Falls back to Twilio `<Say>` |
| Outbound | `app/outbound.py` | Parallel dialling, Semaphore(5), dedup, retries | Failed dial retried max 2x, then logged as failed |
| Store | `app/db.py` | SQLite: calls, turns, outbound_jobs | UNIQUE(phone, drive_id, call_date) blocks duplicates |
| Data | `data/` | 30 mock students, 6 mock drives, 12 FAQs | All labelled MOCK; no real data |

## Why Gather, not Media Streams (first build)

Twilio `<Gather input="speech">` does the speech-to-text for us, returns
plain text, and we reply with one `<Play>` / `<Say>`. That is reliable,
testable without a phone (the simulator uses the same code path), and
fast enough: rule-based dialogue is under 100 ms, so a turn is dominated
by Twilio + TTS network time, not by our code. Full-duplex Media Streams
(streaming STT → LLM → streaming TTS, barge-in) is the documented next
step, not the first build — it adds latency, cost, and failure modes we
do not need for this challenge.

## Latency budget per turn (target: under ~3 s)

| Stage | Budget | Measured (simulator, rule-based) |
|---|---|---|
| Twilio STT (Gather) | ~1 s | Twilio-side, not in our log |
| Dialogue (rule-based) | <100 ms | <5 ms in load test |
| Sarvam TTS | <2 s (timeout) | Falls back to `<Say>` after 2 s |
| Total (our side) | <2.5 s | See `load_test_results.json` |

## Failure handling

| Failure | What happens |
|---|---|
| Sarvam slow / down / no key | Twilio `<Say>` speaks the same reply |
| Gemini slow / down / no key | Rule-based reply is used; Gemini is never required |
| Twilio webhook error | `try/except` in `/voice/turn` returns apology + callback + `<Hangup/>` |
| Caller silent (5 s) | Gather times out → prompt again, then hang up politely |
| Caller hangs up | Twilio status callback logs the call as completed/failed |
| Duplicate outbound trigger | UNIQUE constraint skips it; trigger reports `skipped_duplicates` |
| No answer / busy | Logged as `no_answer`; retried max 2x with backoff 5 s / 15 s |
| Out-of-scope question | Declined plainly + callback offered; nothing is invented |

## Scaling plan

**Now (this build):** 5 parallel outbound calls (`asyncio.Semaphore(5)`),
one FastAPI worker, one SQLite file, one Twilio number.

**To 10,000 outbound people:**
1. Replace the in-process list with a queue (Redis / SQS / a `pending` jobs table) and N workers.
2. Each worker dials with the same Semaphore(5) per worker; add workers, not a bigger semaphore.
3. Dedup stays in the database (UNIQUE phone+drive+date) — it works across workers.
4. Twilio: use subaccounts / multiple numbers, respect the trial limit (verified numbers only on trial; paid account needed for real scale), and stay inside TRAI DLT rules for India.
5. Cost per call (paid, estimate): Twilio voice ~₹1–2/min + Sarvam STT ₹0.49/min + TTS ~₹0.20/call + Gemini free tier — roughly ₹3–5 for a 2-minute call. Measure it, do not guess it in the report.

**To 1,000 simultaneous inbound calls:**
1. Bottleneck MEASURED by `scripts/load_test.py` (HTTP mode, rule-based only):
   p50 grows roughly linearly with N — N=10: 291 ms, N=20: 462 ms,
   N=50: ~1.2 s, N=100: ~2.3 s (p95 ~4.4 s), 0 errors. The dialogue
   engine itself is <0.1 ms in-process and a single sequential HTTP turn
   is ~50 ms, so the bottleneck is the **SQLite single-writer lock**:
   every turn commits 1–2 write transactions and writers serialise.
   (WAL + `synchronous=NORMAL` already cut N=100 p95 from ~6.9 s to ~4.4 s.)
2. Fix: Postgres instead of SQLite (real concurrent writers), or an
   async log-writer queue so the reply is not held up by the log commit.
   Run FastAPI behind Gunicorn/Uvicorn with multiple workers, cache the
   mock data in memory (already loaded once at startup).
3. Sarvam TTS: cache repeated replies (greeting, verify prompt) as pre-made mp3s; only generate unique answers live.
4. Add a load balancer, health checks, and a circuit breaker: if Sarvam is slow, switch all calls to `<Say>` for 60 s.

## Limitations (honest)

- Gather turn-taking: no barge-in / interruption mid-sentence, no full-duplex streaming yet.
- Twilio trial: only verified numbers (max 5), 75 voice minutes, 30 days.
- Exotel trial (7 days) is the India-first alternative; not wired in yet.
- Gemini is optional and never used for eligibility/dates — those are always rule-based, so a wrong LLM answer cannot change a drive fact.
- Mock data only. No real student data, no DLT registration, no production compliance.
