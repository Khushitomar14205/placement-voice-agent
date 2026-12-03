# Call evidence — 5 calls (TEMPLATE — do not invent)

**Status: TEMPLATE ONLY. No real call has been recorded yet. Every field below
must be filled from the SQLite call log (`GET /calls/{call_id}`) and the
Twilio call record after the real test calls. Do NOT write a transcript from
memory — copy it from the log. Do NOT invent a call, a call ID, a duration,
or an outcome.**

- All data is MOCK (30 mock students, 6 mock drives). Testers are consenting
  friends on verified Twilio trial numbers. Refer to them as Tester 1/2/3
  in this file; do not put real names or real phone numbers here. Show
  phone numbers masked (e.g. `+91 98XXX XXX30`).
- Audio recordings: only with each tester's consent. If a tester declines
  audio, write "transcript only, no audio recording" and keep the transcript.
- The 5 planned scenarios are fixed below. If a scenario plays out
  differently on the day (e.g. a no-answer instead of an answer), record
  what actually happened — do not rewrite it to match the plan.

## How to fill one call (repeat for each)

1. After the call, open `GET /calls/{call_id}` and copy: call ID, stage
   timestamps, transcript lines, outcome, retry count, errors, latencies.
2. Paste the transcript exactly as logged (user line, then agent line,
   in order). Add `[silence 5s]` / `[caller hung up]` markers only if the
   log shows them.
3. Write the duration from the Twilio call record, not from a stopwatch.

---

## Call 1 — Outbound, English

**Status: FILLED from the call log, 3 Dec 2026. Turns 1–5 are the clean
evidence; turn 6 is a known bug (fixed after the call) — trim the
submitted recording before turn 6.**

| Field | Value |
|---|---|
| Call ID | `15a86bdf29fc85ba2696aa939ef21ac3` |
| Date / time (IST) | Thursday 2026-12-03, 12:05:25–12:06:56 IST |
| Channel | Outbound (Exotel Voicebot, triggered by `POST /exotel/outbound`, Cognizant drive; job dialled the tester's number) |
| Language | English, with one question in Hindi (turn 4) |
| Tester (mock student played) | Tester 2 as Ananya Singh, roll 2024002, CSE-AI&ML, CGPA 8.50 |
| Drive | Cognizant GenC, 2026-12-09, MIET Meerut — Main Auditorium, CTC 4.50 LPA |
| Duration | 91 s (from the call log: started 1796279725.30, ended 1796279816.25) |
| Outcome | completed |
| Retries | 0 |
| Errors / fallback used | None in the log (`error: null`, 0 interruptions). Turn 6 is a dialogue bug, not a failure: the tester answered the attendance question with "ओके।" (Devanagari) and the agent did not recognise it as yes — fell through to out of scope. Fixed after the call (commit `f685155`, Devanagari yes/no). |
| Latency per turn (ms) | Total per turn: 1898, 4878, 1862, 2479, 2101, 541. STT 472–651 ms; TTS 1210–4279 ms (longest is the verified drive announcement, turn 2). Q&A turns are inside the ~3 s target. |
| Audio recording | Transcript only in this repo. Audio was recorded by Exotel (Record=true on the outbound call) — download from Exotel dashboard, Calls > Inbox > this call. `recording_url` is null in the local log because Exotel's status callback cannot reach localhost. |

**Transcript (copied from `GET /calls/15a86bdf29fc85ba2696aa939ef21ac3`):**

> Agent (opening greeting, spoken at pickup — cached greeting, not a logged turn): "Namaste, this is the MIET placement drive assistant. May I have your roll number and branch, please?"
>
> Tester: "2024002."
>
> Agent: "Thank you, I have your roll number. Now please tell me your branch."
>
> Tester: "CSE AI and ML."
>
> Agent: "Thank you Ananya Singh. You are verified. The next drive is Cognizant, GenC AI and Analytics, on 2026-12-09, 9:00 AM - 1:00 PM, at MIET Meerut - Main Auditorium. CTC is 4.50 LPA. You can ask me if you are eligible, or about rounds and documents."
>
> Tester: "Am I eligible?"
>
> Agent: "Yes Ananya Singh, you are eligible for Cognizant."
>
> Tester: "Kya kya documents laane honge?"
>
> Agent: "Cognizant ke liye ye documents layein: Resume, College ID, 2 passport photos, Marksheets."
>
> Tester: "ओके, थैंक यू।"
>
> Agent: "Jaane se pehle — kya aap 2026-12-09 ko Cognizant drive mein attend karenge?"
>
> Tester (turn 6 — trim the recording before this): "ओके।"
>
> Agent (turn 6 — known bug, fixed after the call): "Maaf kijiye, isme main madad nahi kar sakta. Main sirf placement drives ke baare mein bata sakta hoon — eligibility, date, venue, CTC, rounds, aur documents. Kya aap placement office se callback chahte hain?"

**What this call proves:** outbound call works; verification by roll + branch
before any personal detail; the drive is announced by the agent; eligibility
and documents answered in the same call, including a Hindi question answered
in Hindi; attendance asked last. The final turn is excluded from the
submitted cut (see note above).

---

## Call 2 — Outbound, Hindi

| Field | Value |
|---|---|
| Call ID | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Date / time (IST) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Channel | Outbound (Twilio, same batch as Call 1 — one of the 3 simultaneous calls) |
| Language | Hindi |
| Tester (mock student played) | Tester 2 as Ananya Singh, roll 2024002, CSE-AI&ML, CGPA 8.50 **[confirm from log]** |
| Drive | Cognizant GenC, 2026-12-09, MIET Meerut — Main Auditorium, CTC 4.50 LPA |
| Duration | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Outcome | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Retries | **[TO FILL AFTER REAL CALLS — do not invent]** (expected 0) |
| Errors / fallback used | **[TO FILL AFTER REAL CALLS — do not invent]** (expected none) |
| Latency per turn (ms) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Audio recording | **[TO FILL AFTER REAL CALLS — do not invent]** (file path, or "transcript only") |

**Transcript (copy from the log):**

> **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Agent: **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Tester: **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Agent: **[TO FILL AFTER REAL CALLS — do not invent]**

**What this call proves:** Hindi/Hinglish conversation in the same system;
language sticks for the rest of the call; venue + CTC answered from mock data.

---

## Call 3 — Inbound, verified

| Field | Value |
|---|---|
| Call ID | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Date / time (IST) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Channel | Inbound (tester dialled the Twilio number) |
| Language | **[TO FILL AFTER REAL CALLS — do not invent]** (English or Hindi) |
| Tester (mock student played) | Tester 3 as Rohan Gupta, roll 2024003, CSE, CGPA 7.90 **[confirm from log]** |
| Drive | Cognizant GenC, 2026-12-09 |
| Duration | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Outcome | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Retries | **[TO FILL AFTER REAL CALLS — do not invent]** (n/a for inbound) |
| Errors / fallback used | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Latency per turn (ms) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Audio recording | **[TO FILL AFTER REAL CALLS — do not invent]** (file path, or "transcript only") |

**Transcript (copy from the log):**

> **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Agent (verification prompt): **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Tester (roll + branch): **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Agent (verified): **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Tester (question): **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Agent (answer): **[TO FILL AFTER REAL CALLS — do not invent]**

**What this call proves:** no personal detail is shared before roll number +
branch both match; after verification, date/venue/eligibility are answered
from the mock data.

---

## Call 4 — Inbound, out-of-scope + callback

| Field | Value |
|---|---|
| Call ID | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Date / time (IST) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Channel | Inbound (tester dialled the Twilio number) |
| Language | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Tester (mock student played) | **[TO FILL AFTER REAL CALLS — do not invent]** (any verified mock student) |
| Drive | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Duration | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Outcome | **[TO FILL AFTER REAL CALLS — do not invent]** (expected: completed, callback requested) |
| Retries | **[TO FILL AFTER REAL CALLS — do not invent]** (n/a for inbound) |
| Errors / fallback used | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Latency per turn (ms) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Audio recording | **[TO FILL AFTER REAL CALLS — do not invent]** (file path, or "transcript only") |

**Transcript (copy from the log):**

> **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Tester (out-of-scope question, e.g. "What is the weather today?"):
> **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Agent (decline + callback offer): **[TO FILL AFTER REAL CALLS — do not invent]**
>
> Tester (callback yes/no): **[TO FILL AFTER REAL CALLS — do not invent]**

**What this call proves:** out-of-scope questions are declined plainly, no
answer is invented, and a callback from the placement office is offered
and logged (`callback_requested` in the call state).

---

## Call 5 — No-answer + retry, OR failure-fallback call

Pick whichever happened on the day and delete the other option. Record what
actually happened.

| Field | Value |
|---|---|
| Call ID | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Date / time (IST) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Channel | **[TO FILL AFTER REAL CALLS — do not invent]** (outbound retry / inbound with fallback) |
| Language | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Tester (mock student played) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Drive | Cognizant GenC, 2026-12-09 |
| Duration | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Outcome | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Retries | **[TO FILL AFTER REAL CALLS — do not invent]** (outbound: max 2, backoff 5 s then 15 s — see `app/outbound.py`) |
| Errors / fallback used | **[TO FILL AFTER REAL CALLS — do not invent]** (e.g. `no_answer`, then retry; or Sarvam down → Twilio `<Say>` fallback, `used_fallback: true`) |
| Latency per turn (ms) | **[TO FILL AFTER REAL CALLS — do not invent]** |
| Audio recording | **[TO FILL AFTER REAL CALLS — do not invent]** (file path, or "transcript only") |

**Transcript / log extract (copy from the log):**

> **[TO FILL AFTER REAL CALLS — do not invent]**

**What this call proves:** failure is handled, logged, and retried — the call
never goes silent and the failure is visible in the call log, not hidden.

---

## Checklist before submitting this file

- [ ] All 5 call IDs exist in `GET /calls` and match the IDs written here
- [ ] Every transcript line matches the log exactly
- [ ] No real names or real phone numbers anywhere in this file
- [ ] No **[TO FILL AFTER REAL CALLS — do not invent]** markers left
- [ ] Audio files (if any) are listed with paths, and each tester consented
