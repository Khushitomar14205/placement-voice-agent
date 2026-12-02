# Placement Drive Assistant — Phone Voice Agent (AIML Hiring Challenge)

A phone voice agent for **MIET Meerut final-year students**. It reminds
eligible students about a company drive (outbound) and answers their
questions when they call in (inbound) — in English and Hindi/Hinglish.

**All data is MOCK.** Fictional students, drives, and phone numbers
(`+91 98XXXXXXXX`). No real student data, no real keys, no payment details.

## What it does

- **Outbound:** trigger from a CSV / API, 5 calls in parallel, personalised
  greeting, max 2 retries, **no duplicate calls** (SQLite UNIQUE on
  phone + drive + date), and questions answered in the same call.
- **Inbound:** the caller is verified by **roll number + branch** before
  ANY personal detail is shared. Then it answers from the mock data:
  eligibility, date, venue, CTC, rounds, documents, dress code, mock
  interview reschedule, result date, who to contact. Out-of-scope
  questions are declined plainly and a callback is offered.
- **Every call:** English and Hindi in the same call, memory within the
  call (name, drive, language), replies in about 3 seconds, and graceful
  handling of silence, hang-ups, and errors. A call **never goes silent**:
  if Sarvam or Gemini fails, Twilio `<Say>` speaks the same reply.

## Architecture in plain words

1. Twilio rings the student (or the student rings us) and listens with
   `<Gather input="speech">`. Twilio turns speech into text for us.
2. Our FastAPI app gets that text and runs a **rule-based dialogue
   engine** (`app/dialogue.py`). It is a set of if/else rules over the
   mock CSVs — fast (<100 ms), deterministic, and explainable in an
   interview. Gemini is optional, only for open questions, with a
   2.5-second timeout and a rule-based fallback.
3. The reply is spoken with **Sarvam Bulbul TTS** (Hindi + English),
   saved as an mp3, and played back with Twilio `<Play>`. If Sarvam
   is slow or down, Twilio `<Say>` speaks the reply instead.
4. **Everything is logged to SQLite** (`data/placement.db`): call ID,
   stage timestamps, transcript (user + agent), outcome, retries,
   errors, and latency per stage (dialogue / TTS / total).
   Search it at `GET /calls` and `GET /calls/{call_id}`.

Full diagram + scaling plan: `docs/ARCHITECTURE.md`.

## Setup in 10 steps

1. `python3 -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. `cp .env.example .env` — leave keys empty for now; the simulator works without them.
4. `python scripts/seed_db.py` — creates the database, prints mock counts.
5. `python -m pytest -q` — all tests should pass.
6. `bash run.sh` — or `uvicorn app.twilio_app:app --port 8000`.
7. Open `http://localhost:8000/simulator` — try Hello → `roll 2024001 branch CSE AI ML` → `Am I eligible for Cognizant?` → `Mujhe venue batayein`.
8. `curl http://localhost:8000/health` — should return `{"status": "ok", ...}`.
9. Dry-run outbound: `python scripts/trigger_outbound.py --drive-id cognizant-genc` — with no Twilio keys it logs jobs as `dry_run` and dials nothing.
10. Load test: `python scripts/load_test.py --n 50` (then `--n 100`).

## Test WITH a real phone (Twilio + ngrok)

1. Create a **free Twilio trial** (no card): 75 voice minutes, 30 days,
   calls only to **verified numbers (max 5)**. Verify your friends'
   numbers in the Twilio console first, with their consent.
2. Put `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`
   in `.env`. Never commit `.env` (it is in `.gitignore`).
3. `ngrok http 8000` and set `PUBLIC_BASE_URL=https://<your-ngrok-url>`
   in `.env`, then restart the server.
4. In Twilio, set the phone number's voice webhook to
   `https://<your-ngrok-url>/voice/inbound` and the status callback to
   `https://<your-ngrok-url>/voice/status`.
5. Call the Twilio number (inbound) or run the trigger (outbound).
   For Sarvam TTS, add `SARVAM_API_KEY` (₹100 free credits on signup).
   For Gemini, add `GEMINI_API_KEY` (free tier) — optional, never required.

## Test WITH a real phone (Exotel — the live path)

Twilio's console Buy-a-number page errors on this account, so Exotel
is the live telephony path and Twilio stays as fallback in the code.
Exotel trial: 500 credits, 7 days, one trial ExoPhone assigned
automatically, outbound only to **verified users**.

1. Sign up at exotel.com (free trial, no card), verify your number by
   missed call. Dashboard -> **Phone Numbers / Virtual Numbers** shows
   your trial ExoPhone and the account PIN.
2. Add testers: **Manage -> Co-workers and Groups -> INVITE** (name,
   email, phone, role User). Each tester verifies by missed call to
   Exotel's verification number + answering Exotel's verification
   call back. No account creation and no charge for them. Inbound
   callers from unverified numbers are asked for the account PIN first.
3. Dashboard -> **API Credentials**: copy `EXOTEL_SID`, `EXOTEL_API_KEY`,
   `EXOTEL_API_TOKEN` into `.env`, plus `EXOTEL_EXOPHONE` and
   `EXOTEL_APP_ID` (the App Bazaar flow id, e.g. `1407732`). Never
   commit `.env`. Give keys via the secure entry, never in chat.
4. `ngrok http 8000`, set `PUBLIC_BASE_URL` in `.env`, restart
   (see `docs/NGROK_SETUP.md`).
5. In App Bazaar, open your flow ('mietstudent1 Landing Flow') and
   set its **Passthru applet URL** to
   `https://<your-ngrok-url>/exotel/inbound`. The flow's own URL is
   what outbound API calls use as `Url` (see `app/exotel.py`).
6. Testers map to mock students **locally only**: copy
   `data/test_mapping.example.json` to `data/test_mapping.json` and
   fill in their real phones -> mock student ids (e.g. `S001`).
   `data/test_mapping.json` is git-ignored and must never be committed.
   With no mapping file, the agent falls back to asking for roll +
   branch like any other caller. Real numbers never go in
   `students.csv`, `drives.csv`, or git.
7. Dial: `curl -X POST http://localhost:8000/exotel/outbound -d
   '{"phone": "+91...", "drive_id": "cognizant-genc"}'` — with no
   Exotel keys it logs `dry_run` and dials nothing.

**Exotel is DTMF, not speech.** ExoML `<Gather>` collects key presses
only — it has no speech input like Twilio's `<Gather input="speech">`.
So on Exotel the caller presses 1 for English / 2 for Hindi, keys
their 7-digit roll, presses 1-4 for branch, then 1-6 for a question
(1 eligibility, 2 date, 3 venue, 4 CTC, 5 rounds, 6 documents,
0 callback, 9 goodbye). The digits are translated to the same
sentences `app/dialogue.py` understands, so both providers run the
exact same dialogue engine and the exact same eligibility code.
Recording: Exotel `Record=true` on outbound calls (consent-only);
the recording URL arrives in `POST /exotel/status` and is stored on
the call record.

## Files

| Path | What it is |
|---|---|
| `app/twilio_app.py` | FastAPI app: voice webhooks, simulator API, call-log API, trigger |
| `app/exotel.py` | Exotel adapter: ExoML webhooks (DTMF), outbound via Exotel API, test mapping |
| `app/dialogue.py` | Rule-based dialogue: language, verification, intents, eligibility |
| `app/verify.py` | Roll no. + branch verification |
| `app/speech.py` | Sarvam STT/TTS with timeout + Twilio `<Say>` fallback |
| `app/outbound.py` | Parallel dialling (Semaphore 5), dedup, retries |
| `app/db.py` | SQLite: calls, turns, outbound_jobs + search |
| `app/data_loader.py` | Loads the mock CSVs / FAQ |
| `data/students.csv` | 30 mock students |
| `data/drives.csv` | 6 mock drives (Cognizant, TCS, Infosys, Wipro, Accenture, HCLTech) |
| `data/faq.json` | 12 Q&As, each in English + Hindi |
| `data/outbound_list.csv` | Example trigger list: 5 students, Cognizant drive |
| `data/test_mapping.example.json` | Shape of the local-only phone -> mock student mapping |
| `docs/NGROK_SETUP.md` | Expose localhost with ngrok (free tier) + webhook checklist |
| `scripts/seed_db.py`, `scripts/trigger_outbound.py`, `scripts/load_test.py` | Seed, trigger, load test |
| `tests/` | pytest: dialogue, verification, dedup, outbound, exotel |
| `static/simulator.html` | Browser simulator (no phone needed) |
| `docs/ARCHITECTURE.md` | Diagram, latency budget, failure table, scaling plan |

## API quick reference

- `GET /health` — status + which providers are configured
- `GET /simulator` — browser simulator page
- `POST /api/simulate/turn` — `{"text": "...", "drive_id": "cognizant-genc"}` → reply + intent + latency
- `POST /trigger/outbound` — `{"drive_id": "cognizant-genc"}` → jobs created / skipped
- `POST /exotel/inbound`, `POST /exotel/turn`, `POST /exotel/status` — Exotel ExoML webhooks (DTMF)
- `POST /exotel/outbound` — `{"phone": "+91...", "drive_id": "cognizant-genc"}` → one Exotel call (dry-run without keys)
- `GET /calls?outcome=&phone=` and `GET /calls/{call_id}` — searchable call log
- `POST /voice/inbound`, `POST /voice/outbound`, `POST /voice/turn`, `POST /voice/status` — Twilio webhooks

## Scaling plan (summary)

Now: 5 parallel outbound calls, one worker, SQLite. To 10,000 outbound:
queue + workers, dedup stays in the DB, Twilio subaccounts / more
numbers. To 1,000 simultaneous inbound: multiple FastAPI workers,
Postgres instead of SQLite, cache repeated TTS audio, circuit-breaker
to `<Say>` if Sarvam is slow. Details + bottleneck in
`docs/ARCHITECTURE.md` and `load_test_results.json`.

## Limitations (honest)

- Gather turn-taking only: no barge-in, no full-duplex Media Streams yet
  (documented next step in `docs/ARCHITECTURE.md`).
- Twilio trial: verified numbers only, 75 minutes, 30 days.
- Mock data only. No DLT registration, no production compliance.
- Gemini is never used for eligibility, dates, or CTC — those answers
  always come from the rule-based engine and the mock data.

## Compliance

- Mock data only; no real student records.
- Trial accounts call only verified numbers, with consent.
- No payment details anywhere; keys live only in `.env` (git-ignored).
- No Vapi / Retell / Bland — the core is our own FastAPI + Twilio + Sarvam code.
