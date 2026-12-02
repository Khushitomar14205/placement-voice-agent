# Placement Drive Assistant — Phone Voice Agent (DRAFT)

**AIML Hiring Challenge | Khushi Tomar, B.Tech CSE (AI & ML), MIET Meerut**
**Submission: code (GitHub), demo video (max 7 min), 5 call transcripts, this report**
**Status: DRAFT — real-call numbers are marked [TO FILL AFTER REAL CALLS] and
must be replaced from the call log before submission. Nothing in this draft
invents a call, a recording, or a measured result.**

## 1. Architecture

**Use case.** A voice agent for the MIET placement office. Outbound: it calls
eligible final-year students to remind them about a company drive — date,
venue, documents, slot. Inbound: a student calls in, is verified by roll
number + branch, and then asks about eligibility, date, venue, CTC, rounds,
documents, dress code, mock-interview rescheduling, result date, or who to
contact. Out-of-scope questions are declined plainly and a callback is
offered. Every call works in English and Hindi/Hinglish, and the agent
remembers the caller, the drive, and the language for the rest of the call.

**How a turn works.** (1) Twilio carries the call and listens with
`<Gather input="speech">`; Twilio returns the caller's words as text.
(2) Our FastAPI app (`app/twilio_app.py`) hands that text to a rule-based
dialogue engine (`app/dialogue.py`) — if/else rules over mock data, no
network call, so it cannot fail the way a cloud API can. Gemini (free tier)
is optional and only for open questions, with a 2.5-second timeout; any
slowness or error falls back to the rule-based reply. Eligibility, dates,
venue and CTC never come from Gemini — always from the rule-based engine
and the mock data, so a wrong LLM answer cannot change a drive fact.
(3) The reply is spoken with Sarvam Bulbul TTS, saved as an mp3, and played
with Twilio `<Play>`; if Sarvam is slow (>2 s) or down, Twilio `<Say>`
speaks the same reply. (4) Every turn is written to SQLite
(`data/placement.db`): call ID, stage timestamps, transcript, outcome,
retries, errors, latency per stage. Searchable at `GET /calls` and
`GET /calls/{call_id}`. Full diagram: `docs/architecture-diagram.png` and
`docs/ARCHITECTURE.md`.

**Why Gather, not streaming.** Full-duplex Media Streams (streaming STT →
LLM → streaming TTS, with barge-in) is the better end state, but it adds
latency, cost, and failure modes. Gather turn-taking is reliable, testable
without a phone — the browser simulator uses the same code path — and fast
enough for this challenge. Streaming is the documented next step, not the
first build.

**Data.** Mock only: 30 fictional students (`data/students.csv`), 6 fictional
drives (`data/drives.csv`: Cognizant GenC 9 Dec 2026, TCS NQT 12 Dec,
Infosys 15 Dec, Wipro 17 Dec, Accenture 19 Dec, HCLTech 21 Dec), 12 FAQs in
English + Hindi (`data/faq.json`). No real student records, no real phone
numbers in the repo (mock format `+91 98XXXXXXXX`).

**Outbound engineering.** Trigger from a CSV (`data/outbound_list.csv`) or
`POST /trigger/outbound`. Parallel dialling is capped by
`asyncio.Semaphore(5)` — at most 5 calls at once. Dedup is enforced by a
SQLite UNIQUE constraint on phone + drive + date, so triggering twice can
never dial the same student twice for the same drive. Failed dials retry at
most twice (backoff 5 s, then 15 s); a no-answer is logged, not retried
blindly. The greeting is personalised from the student record and their
language preference. Questions are answered in the same call by the same
dialogue engine as inbound.

## 2. Measured latency per turn

**What p50 / p95 mean.** p50 is the median turn: half of all turns were
faster, half slower. p95 is the slow end: 95% of turns were faster, so 1 in
20 turns was slower than this. For a voice agent the p95 matters as much as
the median — one slow turn in twenty is a silence the caller notices. The
challenge target is a reply in about 3 seconds.

**How it was measured.** `scripts/load_test.py` fires N concurrent turns at
`POST /api/simulate/turn` (rule-based path only — no Twilio, no Gemini, so
the numbers below measure our code + logging, not the phone network).
Separately, a single sequential turn through the same endpoint takes
~50 ms, and the dialogue engine in-process takes <0.1 ms. The load-test
file `load_test_results.json` is the source for the N=100 row.

| Concurrent turns (N) | p50 | p95 | Max | Errors | Throughput |
|---|---|---|---|---|---|
| 1 (sequential) | ~50 ms | — | — | 0 | — |
| 10 | 291 ms | **[TO FILL AFTER REAL CALLS]** | — | 0 | — |
| 20 | 462 ms | **[TO FILL AFTER REAL CALLS]** | — | 0 | — |
| 50 | ~1.2–1.4 s | ~2.2–2.4 s | — | 0 | — |
| 100 | 2,632 ms | 4,863 ms | 5,096 ms | 0 | 18.7 / sec |

**Reading the table honestly.** The ~3 s target holds easily for one caller
(~50 ms) and comfortably up to 20 concurrent callers (p50 462 ms). At 50
concurrent callers the median is still inside 3 s but the slow tail
(p95 ~2.2–2.4 s) is close to the limit. At 100 concurrent callers the
median (2.6 s) is inside 3 s but the p95 (4.9 s) breaks it — about 1 turn
in 20 would feel slow. And these are simulator numbers: a real phone turn
adds Twilio speech recognition (~1 s, Twilio-side) and Sarvam TTS (up to
2 s before the fallback fires), so a real-call turn can exceed 3 s even
when our side is fast. Real-call per-turn latency from the 5 evidence
calls: **[TO FILL AFTER REAL CALLS]** (copy dialogue/TTS/total ms from
`GET /calls/{call_id}` for each call; do not guess).

**Where the time goes.** The dialogue engine is <0.1 ms in-process, so the
code that decides the answer is not the problem. The measured bottleneck is
the SQLite single-writer lock: every turn commits 1–2 write transactions
and writers serialise, so p50 grows roughly linearly with N. WAL mode plus
`synchronous=NORMAL` already cut the N=100 p95 from ~6.9 s to ~4.4 s in an
earlier run (see `docs/ARCHITECTURE.md`); the current file shows 4,863 ms.
The fix is in Section 3.

## 3. Load-test results and scaling plan

**Load-test results.** HTTP mode, rule-based only, no Gemini, no Twilio.
N=100: 100 turns, 0 errors, wall time 5.34 s, throughput 18.7 turns/sec,
p50 2,632 ms, p95 4,863 ms, max 5,096 ms (`load_test_results.json`). Smaller
runs show the same linear growth (N=10: p50 291 ms; N=20: p50 462 ms;
N=50: p50 ~1.2–1.4 s, p95 ~2.2–2.4 s). Zero errors at every level tested —
the system gets slow before it breaks, which is the right failure order
for a phone agent. Not yet load-tested: real Twilio audio, Gemini enabled,
or N above 100. Those are **[TO FILL AFTER REAL CALLS]** if time allows;
they are not claimed here.

**To 10,000 outbound people.** The demo dials 5 at a time from one worker.
To reach 10,000: (1) replace the in-process list with a durable queue
(Redis / SQS, or a `pending` jobs table) and N workers; each worker keeps
its own Semaphore(5) — add workers, not a bigger semaphore. (2) Dedup
stays in the database (UNIQUE phone + drive + date), so it works across
workers. (3) Twilio: use subaccounts and multiple numbers, and respect
that a trial account only calls verified numbers — real scale needs a paid
account. (4) Spread dialling across the day (e.g. 10,000 calls at 5
parallel × ~2 min per call ≈ 67 worker-hours; with 20 workers ≈ 3.5
hours) instead of one burst, and honour retries + do-not-call requests.
(5) Keep the per-call log — at 10,000 calls the log is the audit trail,
so move it to Postgres before this scale (see below).

**To 1,000 simultaneous inbound calls.** (1) Replace SQLite with Postgres:
real concurrent writers remove the measured single-writer bottleneck; or,
cheaper, an async log-writer queue so the reply is never held up by the
log commit. (2) Run FastAPI behind Gunicorn/Uvicorn with multiple workers
behind a load balancer, with health checks. (3) Cache the mock data in
memory at startup (already done) and cache repeated TTS audio — the
greeting and verification prompt are the same on every call, so pre-make
those mp3s and generate only unique answers live. (4) Circuit-breaker: if
Sarvam is slow, switch all calls to Twilio `<Say>` for 60 s, then retry.
(5) Gemini stays optional and time-boxed at 2.5 s; eligibility and drive
facts never depend on it. With these changes the per-turn cost is one
dialogue lookup (<0.1 ms) plus one TTS call, and 1,000 concurrent callers
becomes a question of workers and TTS throughput, not of our code.

## 4. Failure handling

A call never goes silent: every error path still returns speech. The table
below is the implemented behaviour (`app/speech.py`, `app/twilio_app.py`,
`app/outbound.py`, `app/dialogue.py`); the demo video shows one row live.

| Service / event | Failure | Fallback | What the caller hears |
|---|---|---|---|
| Sarvam TTS | Slow (>2 s), error, or no key | Twilio `<Say>` speaks the same reply | Same words, different voice; call continues |
| Sarvam STT | Not used on the phone path (Twilio Gather transcribes); error in simulator | Twilio Gather result / typed input | Nothing changes on a real call |
| Gemini | Slow (>2.5 s), error, or no key | Rule-based reply | Same answer, from the mock data |
| Twilio webhook error | Exception in `/voice/turn` | `try/except` returns apology + callback + `<Hangup/>` | "Sorry, something went wrong. The placement office will call you back." |
| Caller silent (5 s) | Gather timeout | Prompt again, then callback offer + hang up | "Hello, are you still there? … or say callback" |
| Caller hangs up | Call ends mid-turn | Twilio status callback logs the call | Nothing — the log records completed/failed |
| No answer / busy | Outbound dial unanswered | Logged as `no_answer`; retried max 2× (5 s, 15 s) | Nothing on the first attempt; the retry calls again |
| Duplicate trigger | Same phone + drive + date twice | UNIQUE constraint skips it; trigger reports `skipped_duplicates` | Nothing — no second call, ever |
| Out-of-scope question | e.g. "What is the weather today?" | Declined plainly + callback offered | "Sorry, I cannot help with that… Would you like a callback?" |
| Wrong roll / branch | Verification fails | No personal details shared | "Sorry, that roll number and branch did not match our records." |

**Failure seen in testing.** **[TO FILL AFTER REAL CALLS]** — write the one
failure shown in the demo video here (which row of the table, which call
ID, what the log shows). Simulator-measured failures so far: none — the
load test ran 100 turns with 0 errors, and the dry-run outbound trigger
logs jobs as `dry_run` and dials nothing when no Twilio keys are set.

## 5. Compliance

- **Mock data only.** 30 fictional students, 6 fictional drives, 12 FAQs.
  No real student records were used, and no real phone numbers appear in
  the repo, the report, or the video.
- **Consent.** Every test call went to a consenting friend on a number
  verified in the Twilio console. Testers consented to the call and, where
  audio is included, to the recording. (Consent statement:
  **[TO FILL AFTER REAL CALLS]** — names withheld; testers are "Tester 1/2/3".)
- **Trial limits respected.** Twilio trial: 75 voice minutes, 30 days,
  verified numbers only (max 5). No call was made to an unverified number.
- **Verification before personal data.** Roll number + branch must both
  match before any personal detail is shared; a failed check shares nothing.
- **No payment details anywhere.** No card was added to any account. Keys
  live only in `.env` (git-ignored); the repo ships `.env.example` only.
- **No all-in-one platform as the core.** No Vapi, Retell, or Bland. The
  core is our own FastAPI + Twilio + Sarvam code; Gemini is an optional
  extra, never required.
- **Honest limits.** Mock data, no DLT registration, no production
  compliance. Real deployment would need TRAI DLT registration for
  India, a privacy notice, a do-not-call list, and human handover — none
  of which is claimed here.

## 6. Budget plan and cost per call

**What the demo cost.** Cash spent: ₹0. Twilio trial (75 free voice
minutes, 30 days), Sarvam ₹100 free credits on signup, Gemini free tier,
ngrok free, GitHub free. A 2-minute demo call consumes 2 of the 75 free
Twilio minutes and a small amount of Sarvam credit for TTS; the 5 evidence
calls together use **[TO FILL AFTER REAL CALLS]** minutes of the trial
allowance (copy from the Twilio usage page).

**Cost formula (per call).** Our phone path uses Twilio Gather for speech
recognition, so Sarvam STT costs ₹0 on a real call. The formula is:

> cost per call = (Twilio voice rate **[TO VERIFY]** × minutes)
> + (Sarvam TTS rate **[TO VERIFY]** × characters spoken)
> + (Sarvam STT ₹0.49/min × minutes, only if the Sarvam STT path is used — ₹0 in our design)
> + (Gemini: ₹0 on the free tier)

Sourced rates used here: Sarvam STT ₹0.49/min; Sarvam ₹100 free credits on
signup. Not yet sourced — do not quote them as fact: the Twilio India
voice per-minute rate and the Sarvam Bulbul TTS rate per 1,000 characters.
Both are marked **[TO VERIFY]** from the providers' pricing pages before
submission. The repo's `docs/ARCHITECTURE.md` contains an early unsourced
estimate ("roughly ₹3–5 for a 2-minute call"); it is **not** repeated here
as a measured figure, because its inputs were not sourced.

**Worked example — a 2-minute call, with only sourced numbers filled in.**
Assume ~900 characters of agent speech (about 6 replies × ~150 characters
— replace with the count from your own call log). Then: Twilio voice =
2 × **[TO VERIFY]**; Sarvam TTS = 0.9 × **[TO VERIFY]** (per 1,000 chars);
Sarvam STT = ₹0 (Gather path); Gemini = ₹0. Total = 2 × Twilio rate +
0.9 × TTS rate. No single rupee total is claimed until the two
**[TO VERIFY]** rates are filled in. For scale: at the formula above,
10,000 two-minute calls cost 10,000 × (that per-call total) — fill in once
the rates are verified; the trial allowance (75 min) covers only ~37 such
calls, so a paid account is required well before 10,000.

**What I would do with a budget.** (1) Paid Twilio number + subaccounts
and enough minutes for real scale; Exotel as the India-first alternative
to price against (trial: 7 days, ₹1000 credits, whitelist max 10).
(2) Postgres + Redis queue + 2–4 FastAPI workers, so the SQLite bottleneck
in Section 2 disappears. (3) Pre-generated TTS for the 20 most common
replies and a circuit-breaker to `<Say>`, cutting TTS spend and latency.
(4) Full-duplex Media Streams with barge-in, so callers can interrupt.
(5) Human handover: a "talk to a person" path that bridges to the
placement office, plus call recording with consent and a DLT-registered
sender. (6) Monitoring: per-turn latency dashboard and an alert if p95
passes 3 s. Each item's price is **[TO VERIFY]** from the provider before
it is quoted; the priority order above is the recommendation.

## Limitations (honest)

- Gather turn-taking only: no barge-in, no full-duplex streaming yet.
- Trial limits: verified numbers only (max 5), 75 minutes, 30 days.
- Load test is HTTP simulator only (rule-based, no Twilio/Gemini audio);
  real-call latency per turn is **[TO FILL AFTER REAL CALLS]**.
- Mock data only; no DLT registration; no production compliance.
- Gemini never decides eligibility, dates, or CTC — those are always
  rule-based, so the agent cannot invent a drive fact.
- The demo video shows 3 simultaneous outbound calls; 5 parallel is the
  code limit (Semaphore 5) and 10,000 / 1,000 are designs, not tests run.

## Sources (for the numbers in this report)

- `load_test_results.json` — N=100: p50 2,632 ms, p95 4,863 ms, max
  5,096 ms, 0 errors, 18.7 turns/sec, wall 5.34 s.
- `docs/ARCHITECTURE.md` — N=10 p50 291 ms; N=20 p50 462 ms; N=50 p50
  ~1.2 s; SQLite single-writer bottleneck; retry/backoff and fallback table.
- `app/dialogue.py`, `app/outbound.py`, `app/speech.py` — dialogue
  <0.1 ms in-process; Semaphore(5); retries max 2 (5 s, 15 s); TTS timeout 2 s.
- `README.md` — 25 pytest tests passed; simulator EN/HI turns work.
- Twilio trial (provider docs): 75 voice minutes, 30 days, verified
  numbers only, max 5. Sarvam (provider docs): ₹100 free credits on
  signup; STT ₹0.49/min. Exotel trial (provider docs): 7 days, ₹1000
  credits, whitelist max 10.
- Real-call evidence: **[TO FILL AFTER REAL CALLS]** — call IDs, durations,
  per-turn latencies, and the failure shown, from `GET /calls/{call_id}`.
