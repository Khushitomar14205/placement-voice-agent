# Placement Drive Assistant — Phone Voice Agent

**AIML Hiring Challenge | Khushi Tomar, B.Tech CSE (AI & ML), MIET Meerut**
**Submission: code (GitHub), demo video (max 7 min), 5 call transcripts, this report**
**Code: https://github.com/Khushitomar14205/placement-voice-agent (public, main)**
**Status: FINAL — every number below is measured from the call log, the load
test, or a provider's own pricing page. Nothing is invented. Where a number
could not be verified, this report says so instead of quoting it.**

## 1. Architecture

**Use case.** A voice agent for the MIET placement office. Outbound: it calls
final-year students to remind them about a company drive — date, venue,
documents, slot — and asks at the end whether they will attend. Inbound: a
student calls in, is verified by roll number + branch, and then asks about
eligibility, date, venue, CTC, rounds, documents, or who to contact.
Out-of-scope questions are declined plainly and a callback is offered. Every
call works in English and Hindi/Hinglish, and the agent remembers the caller,
the drive, and the language for the rest of the call.

**How a turn works (the live path).** (1) Exotel carries the call. Its
Voicebot applet (AgentStream) opens a bidirectional WebSocket to our server
and streams the caller's audio (raw PCM, 8 kHz). (2) Our FastAPI voicebot
(`app/voicebot.py`, port 8001) detects the end of an utterance with an energy
voice-activity detector (~700 ms of silence, 15 s cap), then sends the audio
to Sarvam Saaras v4 for speech-to-text. (3) The text goes to a rule-based
dialogue engine (`app/dialogue.py`) — if/else rules over mock data, no
network call, so it cannot fail the way a cloud API can. Eligibility, dates,
venue and CTC always come from the rule-based engine and the mock data, so
no language model can change a drive fact. Gemini is **not used in v1** —
rule-based only; the code has a documented plug-in point for it, with a
2.5-second timeout and a rule-based fallback. (4) The reply is spoken with
Sarvam Bulbul v4-flash TTS, converted to raw PCM, and streamed back through
the WebSocket; Exotel plays it to the caller. The two fixed greetings are
pre-synthesised at startup and served from a cache, because Exotel fails a
Voicebot session if the server does not respond within 10 seconds — the
first greeting reached the caller in 1.9 s on a live test. A caller can
interrupt: a reply stops only on 300 ms of sustained speech, so line noise
and a short "hmm" never cut an answer off mid-sentence. (5) Every turn is
written to SQLite (`data/placement.db`): call ID, stage timestamps,
transcript, outcome, retries, errors, latency per stage (STT, dialogue, TTS,
total). Searchable at `GET /calls` and `GET /calls/{call_id}`. Setup steps:
`docs/VOICEBOT_SETUP.md`.

![Figure 1 — Architecture: Exotel Voicebot carries the call; our FastAPI voicebot answers with Sarvam speech and a rule-based dialogue engine; SQLite logs every turn. The DTMF keypad flow and the Twilio code are fallbacks.](docs/architecture-diagram.png)

**Fallback paths.** If speech is unavailable, the same dialogue engine
answers through Exotel's keypad flow (`app/exotel.py`, DTMF Gather: language
1/2, roll number by keypad, branch 1–4, menu 1–6, 7 yes / 8 no, 9 goodbye).
The Twilio code (`app/twilio_app.py`, Gather turn-taking) is kept as a
fallback provider — it was never used for a live call, because Twilio's
console number-buying flow errored and the Exotel path worked first.

**Data.** Mock only: 34 fictional students (`data/students.csv`), 6 fictional
drives (`data/drives.csv`: Cognizant GenC 9 Dec 2026, TCS NQT 12 Dec,
Infosys 15 Dec, Wipro 17 Dec, Accenture 19 Dec, HCLTech 21 Dec), 12 FAQs in
English + Hindi (`data/faq.json`). No real student records, no real phone
numbers in the repo (mock format `+91 98XXXXXXXX`).

**Outbound engineering.** Trigger with `POST /exotel/outbound` (phone +
drive + student roll) or from `data/outbound_list.csv`. Parallel dialling is
capped by `asyncio.Semaphore(5)` — at most 5 calls at once. Dedup is
enforced by a SQLite UNIQUE constraint on phone + drive + date, so
triggering twice can never dial the same student twice for the same drive.
A failed dial (the Exotel API rejecting the call) retries at most twice
(backoff 5 s, then 15 s). A phone that rings but is not answered is logged
as `dialled` with no call record and is **not** retried — the retry covers a
failed dial, not an unanswered phone, and this report states that exactly.
The greeting is personalised from the student record and their language
preference. Questions are answered in the same call by the same dialogue
engine as inbound.

## 2. Measured latency per turn

**What the numbers mean.** A turn is measured from the end of the caller's
utterance to the end of the agent's spoken reply, split into STT, dialogue
and TTS stages and logged on every turn. The challenge target is a reply in
about 3 seconds. The median is the middle turn; the maximum is the slowest
turn, which is the silence the caller notices.

**How it was measured.** `scripts/load_test.py` fires N concurrent turns at
`POST /api/simulate/turn` (rule-based path only — no telephony, no Sarvam,
so the numbers measure our code + logging, not the phone network).
Separately, the 5 evidence calls below are real phone calls on the Exotel
Voicebot path, and their per-turn totals come from `GET /calls/{call_id}`.

| Concurrent turns (N) | p50 | p95 | Max | Errors | Throughput |
|---|---|---|---|---|---|
| 1 (sequential) | ~50 ms | — | — | 0 | — |
| 10 | 291 ms | not recorded | — | 0 | — |
| 20 | 462 ms | not recorded | — | 0 | — |
| 50 | ~1.2–1.4 s | ~2.2–2.4 s | — | 0 | — |
| 100 | 2,632 ms | 4,863 ms | 5,096 ms | 0 | 18.7 / sec |

![Figure 2 — Load test (rule-based simulator): the median turn time grows roughly linearly with concurrent turns. The dashed line is the ~3 s challenge target. N=50 p50 is plotted at 1.3 s, the midpoint of the measured 1.2–1.4 s range.](docs/latency-chart.png)

**Real-call latency (the 5 evidence calls, 3 Dec 2026).** 24 turns in total
across Calls 1–4 (Call 5 had no turns): median 2,243 ms, range 499–4,389 ms,
22 of 24 turns inside the 3 s target. The two slow turns were the long
drive-announcement turn (4,389 ms) and one 3,563 ms turn. On the evidence
calls, STT ran roughly 0.4–0.9 s and TTS roughly 1.2–2.9 s per turn; the
dialogue engine is under 0.1 ms in-process, so the speech services, not
our code, set the turn time.

| Call | What it is | Duration | Turns | Median turn | Slowest turn |
|---|---|---|---|---|---|
| 1 — `8b3837a5d88b4c7acfb1abb8ab0a1ac3` | Outbound, English, verified | 93 s | 7 | 2,178 ms | 4,389 ms |
| 2 — `da51ff6894dec0f49caecb969ae51ac3` | Outbound-triggered, Hindi Q&A, verified | 55 s | 5 | 1,930 ms | 2,723 ms |
| 3 — `58c84eecb06ecfda0688fb0afc111ac3` | Inbound, TCS, verified | 84 s | 7 | 2,397 ms | 3,563 ms |
| 4 — `28bc03f0d67513e5391a9bd2efe31ac3` | Inbound, out-of-scope + callback | 67 s | 5 | 2,458 ms | 2,981 ms |
| 5 — `677e74b3a9d37efec6203498d0961ac3` | Silence / failure-fallback | 60 s | 0 | — | — |

**Reading the table honestly.** The ~3 s target holds for one caller
(~50 ms in the simulator) and comfortably up to 20 concurrent callers
(p50 462 ms). At 50 concurrent callers the median is still inside 3 s but
the slow tail (p95 ~2.2–2.4 s) is close to the limit. At 100 concurrent
callers the median (2.6 s) is inside 3 s but the p95 (4.9 s) breaks it —
about 1 turn in 20 would feel slow. On real calls, 22 of 24 turns met the
target; the two that did not were long replies, not slow decisions. The
measured bottleneck is the SQLite single-writer lock: every turn commits
1–2 write transactions and writers serialise, so p50 grows roughly
linearly with N. WAL mode plus `synchronous=NORMAL` already cut the N=100
p95 from ~6.9 s to ~4.4 s in an earlier run; the fix is in Section 3.

## 3. Load-test results and scaling plan

**Load-test results.** HTTP mode, rule-based only, no Sarvam, no telephony.
N=100: 100 turns, 0 errors, wall time 5.34 s, throughput 18.7 turns/sec,
p50 2,632 ms, p95 4,863 ms, max 5,096 ms (`load_test_results.json`).
Smaller runs show the same linear growth (N=10: p50 291 ms; N=20: p50
462 ms; N=50: p50 ~1.2–1.4 s, p95 ~2.2–2.4 s). Zero errors at every level
tested — the system gets slow before it breaks, which is the right failure
order for a phone agent. Not yet load-tested: real Exotel audio, or N above
100. Those are not claimed here.

**To 10,000 outbound people.** The demo dials 5 at a time from one worker.
To reach 10,000: (1) replace the in-process list with a durable queue
(Redis / SQS, or a `pending` jobs table) and N workers; each worker keeps
its own Semaphore(5) — add workers, not a bigger semaphore. (2) Dedup stays
in the database (UNIQUE phone + drive + date), so it works across workers.
(3) Exotel: use multiple ExoPhones, and respect that a trial account only
calls verified numbers — real scale needs a paid account. (4) Spread
dialling across the day (e.g. 10,000 calls at 5 parallel × ~2 min per call
≈ 67 worker-hours; with 20 workers ≈ 3.5 hours) instead of one burst, and
honour retries + do-not-call requests. (5) Keep the per-call log — at
10,000 calls the log is the audit trail, so move it to Postgres before this
scale (see below).

**To 1,000 simultaneous inbound calls.** (1) Replace SQLite with Postgres:
real concurrent writers remove the measured single-writer bottleneck; or,
cheaper, an async log-writer queue so the reply is never held up by the log
commit. (2) Run FastAPI behind Gunicorn/Uvicorn with multiple workers
behind a load balancer, with health checks. (3) Cache the mock data in
memory at startup (already done) and cache repeated TTS audio — the
greeting is already pre-synthesised at startup; extend that to the
verification prompt and the most common answers. (4) Circuit-breaker: if
Sarvam is slow, fall back to the DTMF keypad flow for 60 s, then retry.
(5) Gemini stays unused in v1; eligibility and drive facts never depend on
any language model. With these changes the per-turn cost is one dialogue
lookup (<0.1 ms) plus one STT + one TTS call, and 1,000 concurrent callers
becomes a question of workers and speech-service throughput, not of our
code.

## 4. Failure handling

A call should never go silent: every error path is logged and either returns
speech or closes the call cleanly with the reason recorded. The table below
is the implemented behaviour (`app/voicebot.py`, `app/exotel.py`,
`app/dialogue.py`, `app/speech.py`); the demo video shows the silence call
and the unanswered dial live.

| Service / event | Failure | Fallback | What the caller hears / what is logged |
|---|---|---|---|
| Sarvam TTS | Slow, error, or no key | Call closes cleanly; error logged (`tts_unavailable`) | The call ends instead of hanging in silence |
| Sarvam STT | Empty transcript twice | Callback offer, then goodbye | "Would you like the placement office to call you back?" |
| Caller silent (8 s) | No speech | One re-prompt, then goodbye; logged `failed` / `caller_silent` | "Hello, are you still there? …" then goodbye |
| Caller hangs up | Call ends mid-turn | Outcome recorded from the log | Nothing — the log records completed/failed |
| No answer / busy | Outbound dial unanswered | Logged as `dialled`, no call record, no retry | Nothing; the dial is visible in the job log |
| Failed dial | Exotel API rejects the call | Retried max 2× (5 s, 15 s), then logged `failed` with the error | Nothing on the failed attempt; the retry calls again |
| Duplicate trigger | Same phone + drive + date twice | UNIQUE constraint skips it; trigger reports `skipped_duplicates` | Nothing — no second call, ever |
| Out-of-scope question | e.g. "What is the weather today?" | Declined plainly + callback offered | "Sorry, I cannot help with that… Would you like a callback?" |
| Wrong roll / branch | Verification fails | No personal details shared | "Sorry, that roll number and branch did not match our records." |
| Exotel session timeout | No server response in 10 s | Greetings pre-synthesised at startup (cache) | Greeting arrives in ~1.9 s, inside the limit |

**Failures seen in testing (recorded honestly, fixes in the repo).**
(1) Silence call `677e74b3` (Call 5): the 8 s re-prompt did **not** fire —
the idle timer was reset by every incoming audio chunk and Exotel streams
continuously. Fixed after the call (commit `bdf12e0`: the timer now moves
only on speech frames; 2 tests added). The call was logged with 0 turns
and ended cleanly. (2) Call 2 `da51ff6894`: the HCLTech trigger was typed
with the phone as `+91<8439901451>` (angle brackets left in from the
command template). The dial worked, but the outbound-job lookup compared
the raw last 10 characters, kept the trailing `>`, and never matched — so
the agent treated the call as inbound, gave no drive announcement, and
answered the HCL Tech question with the Cognizant date (the default
drive). Fixed after the call (commit `8325f87`: the lookup now matches on
digits, and job creation normalises the phone; 2 tests added). (3) The
status callback defaulted any unknown Exotel status to `completed` and
overwrote the voicebot's own outcome — fixed in the same commit as (1).
(4) On the morning of 3 Dec the outbound dial failed six times
(HTTP 401, then 400) before it worked: wrong API host (the account is on
the Singapore cluster, `api.exotel.com`), the From number needing a
0 + 10-digit form, the flow URL needing `http://`, and an undocumented
parameter dropped. Each failure retried twice (retry_count 2 in the log)
and was then fixed; the failed jobs were deleted after the fix. (5) Early
real calls exposed and fixed: verification needing roll + branch in one
turn (now remembered across turns), spelled-out roll numbers and branches
("C S E A I and M L"), Devanagari yes/no ("ओके", "नौ"), the greeting
playing twice, replies cut off by line noise (barge-in now needs 300 ms
of sustained speech), and Hindi replies in the feminine voice for a male
speaker (now masculine). All are covered by tests: **96 pytest tests pass.**

## 5. Compliance

- **Mock data only.** 34 fictional students, 6 fictional drives, 12 FAQs.
  No real student records were used, and no real phone numbers appear in
  the repo, the report, or the video (real numbers are blurred in the
  video edit).
- **Consent.** Every test call went to a consenting friend on a number
  verified in Exotel. Testers consented to the call and, where audio is
  included, to the recording; consent is spoken on camera in the demo
  video. Testers are named only as Tester 1/2 in this report.
- **Trial limits respected.** Exotel trial: calls only to verified numbers.
  No call was made to an unverified number.
- **Verification before personal data.** Roll number + branch must both
  match before any personal detail is shared; a failed check shares
  nothing. Eligibility is always computed from the student record, never
  from what the caller said.
- **No payment details anywhere.** No card was added to any account. Keys
  live only in `.env` (git-ignored); the repo ships `.env.example` only.
- **No all-in-one platform as the core.** No Vapi, Retell, or Bland. The
  core is our own FastAPI + Exotel + Sarvam code; Gemini is not used.
- **Honest limits.** Mock data, no DLT registration, no production
  compliance. Real deployment would need TRAI DLT registration for India,
  a privacy notice, a do-not-call list, and human handover — none of
  which is claimed here.

## 6. Budget plan and cost per call

**What the demo cost.** Cash spent: Rs. 0. Exotel trial (500 credits at
start; 410 remaining at 13:22 IST on 3 Dec 2026 — 90 credits used across
all testing on 2–3 Dec), Sarvam free tier, Gemini unused, ngrok free,
GitHub free. The Sarvam free-credits balance was **not** verified — no
usage/balance endpoint exists; the balance is visible only on the Sarvam
dashboard — so no free-credit figure is claimed here.

**Cost formula (per call, sourced rates only).** Sarvam STT Rs. 0.49/min
(billed per second); Sarvam Bulbul v4-flash TTS Rs. 2.00/1,000 characters
(both from Sarvam's own pricing page, checked 2 Dec 2026). Measured on
the evidence calls: about Rs. 0.13 per spoken turn (roughly 50 characters
of TTS ≈ Rs. 0.10 + ~3 s of STT ≈ Rs. 0.025). So a 7-turn call costs about
**Rs. 0.91** in Sarvam charges. Exotel telephony ran on trial credits
(90 used in total across all testing); the paid Exotel per-minute rate is
**not quoted here** — it must be read from Exotel's pricing page before
it is stated as a fact.

**Worked example — a 7-turn call.** Sarvam: 7 × Rs. 0.13 ≈ Rs. 0.91.
Exotel: trial credits (see above). Total cash cost on the trial: Rs. 0.
For scale: 10,000 such calls would cost about 10,000 × Rs. 0.91 ≈
Rs. 9,100 in Sarvam charges, plus Exotel telephony at its paid rate.

**What I would do with a budget.** (1) Paid Exotel number and minutes,
priced from Exotel's pricing page before quoting. (2) Postgres + Redis
queue + 2–4 FastAPI workers, so the SQLite bottleneck in Section 2
disappears. (3) Pre-generated TTS for the 20 most common replies and a
circuit-breaker to the DTMF flow, cutting TTS spend and latency.
(4) Full-duplex streaming with the barge-in already built, so callers
can interrupt naturally. (5) Human handover: a "talk to a person" path
that bridges to the placement office, plus call recording with consent
and a DLT-registered sender. (6) Monitoring: a per-turn latency
dashboard and an alert if p95 passes 3 s. Each item's price is verified
from the provider before it is quoted; the priority order above is the
recommendation.

## Limitations (honest)

- The spoken path is proven only on the Exotel trial, from one laptop
  behind ngrok; the Twilio path is fallback code, never tested on a live
  call (its console number-buying flow errored).
- Load test is an HTTP simulator only (rule-based, no Sarvam, no telephony);
  real-call latency is measured only on the 24 turns in Section 2.
- The retry covers a failed dial, not an unanswered phone — an unanswered
  phone is logged as `dialled` with no call record.
- Two recorded defects are in the evidence and fixed in the code: the
  silence re-prompt that did not fire (Call 5) and the bracketed trigger
  phone that turned an outbound call into an inbound-form call (Call 2).
- Mock data only; no DLT registration; no production compliance.
- Gemini is not used in v1 and never decides eligibility, dates, or CTC —
  those are always rule-based, so the agent cannot invent a drive fact.
- The demo video shows 3 simultaneous outbound calls (Cognizant
  unanswered, HCLTech answered, TCS answered, 14:12 IST, 3 Dec 2026);
  5 parallel is the code limit (Semaphore 5) and 10,000 / 1,000 are
  designs, not tests run.

## Sources (for the numbers in this report)

- `evidence/transcripts/TEMPLATE_5_CALLS.md` — the 5 call IDs, durations
  and per-turn latencies in Section 2, copied from `GET /calls/{call_id}`.
- `load_test_results.json` — N=100: p50 2,632 ms, p95 4,863 ms, max
  5,096 ms, 0 errors, 18.7 turns/sec, wall 5.34 s; N=10 p50 291 ms;
  N=20 p50 462 ms; N=50 p50 ~1.2–1.4 s, p95 ~2.2–2.4 s.
- `app/dialogue.py`, `app/voicebot.py`, `app/exotel.py`, `app/speech.py`
  — dialogue <0.1 ms in-process; Semaphore(5); retries max 2 (5 s, 15 s);
  greeting cache; 300 ms barge-in bar; 8 s silence re-prompt.
- Sarvam pricing page (checked 2 Dec 2026): STT Rs. 0.49/min; Bulbul v4
  Flash Rs. 2.00/1,000 chars. Measured Sarvam latencies (2 Dec 2026):
  warm TTS ~2.2–2.7 s, STT ~1.7–2.1 s standalone; on live calls STT
  ~0.4–0.9 s and TTS ~1.2–2.9 s per turn.
- Exotel dashboard (3 Dec 2026): trial credits 500 at start, 410
  remaining at 13:22 IST; calls only to verified numbers.
- Repo: 96 pytest tests pass (`pytest tests/ -q`); public at
  https://github.com/Khushitomar14205/placement-voice-agent.
