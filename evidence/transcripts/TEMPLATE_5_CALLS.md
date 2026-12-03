# Call evidence — 5 calls (TEMPLATE — do not invent)

**Status: IN PROGRESS. Calls 1, 3 and 4 are finalised from real calls
(12:15, 12:39 and 12:54 IST, 3 Dec 2026). Calls 2 and 5 are still
empty — fill them from the SQLite call log (`GET /calls/{call_id}`)
after the real test calls. Do NOT write a transcript from memory —
copy it from the log. Do NOT invent a call, a call ID, a duration,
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

**Status: FINALISED, 3 Dec 2026 — this is the submitted take. An earlier
take (`15a86bdf`, 91 s, 12:05 IST) had a turn-6 bug (Devanagari "ओके।"
not recognised as yes) and was replaced by this clean re-take after the
fix (commit `f685155`).**

| Field | Value |
|---|---|
| Call ID | `8b3837a5d88b4c7acfb1abb8ab0a1ac3` |
| Date / time (IST) | Thursday 2026-12-03, 12:15:42–12:17:16 IST |
| Channel | Outbound (Exotel Voicebot, triggered by `POST /exotel/outbound`, Cognizant drive; job dialled the tester's number) |
| Language | English, with Hindi/Hinglish questions (turns 4–7) |
| Tester (mock student played) | Tester 2 as Ananya Singh, roll 2024002, CSE-AI&ML, CGPA 8.50 |
| Drive | Cognizant GenC, 2026-12-09, MIET Meerut — Main Auditorium, CTC 4.50 LPA |
| Duration | 93 s (from the call log: started 1796280342.84, ended 1796280436.22) |
| Outcome | completed |
| Retries | 0 |
| Errors / fallback used | None (`error: null`, 0 interruptions). Clean end to end: verification first try, attendance confirmed with Devanagari "ओके।" (the fix from `f685155` working live), goodbye in Hindi. |
| Latency per turn (ms) | Total per turn: 1800, 4389, 1807, 2178, 2299, 2321, 2097. STT 414–551 ms; TTS 1257–3848 ms (longest is the verified drive announcement, turn 2). Q&A turns are inside the ~3 s target. |
| Audio recording | Transcript only in this repo. Audio was recorded by Exotel (Record=true on the outbound call) — download from Exotel dashboard, Calls > Inbox > this call. `recording_url` is null in the local log because Exotel's status callback cannot reach localhost. |

**Transcript (copied from `GET /calls/8b3837a5d88b4c7acfb1abb8ab0a1ac3`):**

> Agent (opening greeting, spoken at pickup — cached greeting, not a logged turn): "Namaste, this is the MIET placement drive assistant. May I have your roll number and branch, please?"
>
> Tester: "2024002."
>
> Agent: "Thank you, I have your roll number. Now please tell me your branch."
>
> Tester: "C A C A I and M L."
>
> Agent: "Thank you Ananya Singh. You are verified. The next drive is Cognizant, GenC AI and Analytics, on 2026-12-09, 9:00 AM - 1:00 PM, at MIET Meerut - Main Auditorium. CTC is 4.50 LPA. You can ask me if you are eligible, or about rounds and documents."
>
> Tester: "Am I eligible?"
>
> Agent: "Yes Ananya Singh, you are eligible for Cognizant."
>
> Tester: "Kitne rounds honge?"
>
> Agent: "Cognizant ke rounds hain: Aptitude test, Technical interview, HR interview."
>
> Tester: "व्हाट ऑल डॉक्यूमेंट्स आई नीड टू ब्रिंग?"
>
> Agent: "Cognizant ke liye ye documents layein: Resume, College ID, 2 passport photos, Marksheets."
>
> Tester: "ओके, थैंक यू।"
>
> Agent: "Jaane se pehle — kya aap 2026-12-09 ko Cognizant drive mein attend karenge?"
>
> Tester: "ओके।"
>
> Agent: "Bahut achha, 2026-12-09 ko Cognizant drive mein milte hain. All the best. Alvida."

**What this call proves:** outbound call works; verification by roll + branch
before any personal detail (first try, even with STT hearing "CSE" as
"CACA"); the drive is announced by the agent; eligibility, rounds and
documents answered in the same call, including Hindi questions answered in
Hindi; attendance asked last and confirmed with a Devanagari "ओके।".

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

**Status: FINALISED, 3 Dec 2026 — this is the submitted take. The plan
said Rohan Gupta / Cognizant; the call that actually happened was
Ananya Singh asking about TCS — recorded as it happened, per the rule
above.**

| Field | Value |
|---|---|
| Call ID | `58c84eecb06ecfda0688fb0afc111ac3` |
| Date / time (IST) | Thursday 2026-12-03, 12:39:25–12:40:49 IST |
| Channel | Inbound (tester dialled the ExoPhone herself; no outbound job — the verified reply is the inbound form, no drive announcement) |
| Language | English |
| Tester (mock student played) | Tester 2 as Ananya Singh, roll 2024002, CSE-AI&ML, CGPA 8.50 |
| Drive | TCS NQT (Ninja), 2026-12-12, MIET Meerut — Seminar Hall A, CTC 3.60 LPA |
| Duration | 84 s (from the call log: started 1796281765.65, ended 1796281849.79) |
| Outcome | completed |
| Retries | n/a for inbound (0) |
| Errors / fallback used | None (`error: null`, 0 interruptions). Clean end to end: verification first try, TCS date/eligibility/CTC answered, attendance asked about TCS, "No." taken as a decline (the `declined` outcome). |
| Latency per turn (ms) | Total per turn: 1804, 2827, 2397, 2058, 2041, 3563, 2539. STT 444–889 ms; TTS 1169–2922 ms. Q&A turns are inside the ~3 s target; the ask-attendance turn (3563 ms) is the long reply. |
| Audio recording | Transcript only in this repo. Audio was recorded by Exotel (Record=true) — download from Exotel dashboard, Calls > Inbox > this call. `recording_url` is null in the local log because Exotel's status callback cannot reach localhost. |

**Transcript (copied from `GET /calls/58c84eecb06ecfda0688fb0afc111ac3`):**

> Agent (opening greeting, spoken at pickup — cached greeting, not a logged turn): "Namaste, this is the MIET placement drive assistant. May I have your roll number and branch, please?"
>
> Tester: "2024002."
>
> Agent: "Thank you, I have your roll number. Now please tell me your branch."
>
> Tester: "PSC AI and ML."
>
> Agent: "Thank you Ananya Singh. You are verified. How can I help you? You can ask about eligibility, date, venue, CTC, rounds, or documents."
>
> Tester: "When is the TCS drive?"
>
> Agent: "The TCS drive is on 2026-12-12, 10:00 AM - 2:00 PM."
>
> Tester: "Am I eligible for TCA?"
>
> Agent: "Yes Ananya Singh, you are eligible for TCS."
>
> Tester: "What is the CTC?"
>
> Agent: "The CTC for TCS is 3.60 LPA for the Ninja role."
>
> Tester: "Okay, thank you."
>
> Agent: "Before I go — will you be attending the TCS drive on 2026-12-12?"
>
> Tester: "No."
>
> Agent: "No problem, thank you for letting me know. I have noted that you will not attend this drive, and I will not call you again about it. Would you like information about the next drive instead?"

**What this call proves:** no personal detail is shared before roll number +
branch both match; after verification, date/venue/eligibility are answered
from the mock data. Also proves the inbound path (no drive announcement,
agent takes the request) and that a "No." to the attendance question is
taken as a decline, not an error.

---

## Call 4 — Inbound, out-of-scope + callback

**Status: FINALISED, 3 Dec 2026 — this is the submitted take.**

| Field | Value |
|---|---|
| Call ID | `28bc03f0d67513e5391a9bd2efe31ac3` |
| Date / time (IST) | Thursday 2026-12-03, 12:54:17–12:55:23 IST |
| Channel | Inbound (tester dialled the ExoPhone herself; no outbound job — the verified reply is the inbound form, no drive announcement) |
| Language | English |
| Tester (mock student played) | Tester 2 as Ananya Singh, roll 2024002, CSE-AI&ML, CGPA 8.50 |
| Drive | — (no drive discussed; the question was out of scope) |
| Duration | 67 s (from the call log: started 1796282657.10, ended 1796282723.79) |
| Outcome | completed |
| Retries | n/a for inbound (0) |
| Errors / fallback used | None (`error: null`, 0 interruptions). Clean end to end: the weather question asked BEFORE verification was refused until verification (turn 1); after verification the same question was declined with a callback offer; "Yes." booked the callback (`callback` intent). |
| Latency per turn (ms) | Total per turn: 2379, 1766, 2981, 2795, 2458. STT 486–671 ms; TTS 1274–2343 ms. All turns inside the ~3 s target. |
| Audio recording | Transcript only in this repo. Audio was recorded by Exotel (Record=true) — download from Exotel dashboard, Calls > Inbox > this call. `recording_url` is null in the local log because Exotel's status callback cannot reach localhost. |

**Transcript (copied from `GET /calls/28bc03f0d67513e5391a9bd2efe31ac3`):**

> Agent (opening greeting, spoken at pickup — cached greeting, not a logged turn): "Namaste, this is the MIET placement drive assistant. May I have your roll number and branch, please?"
>
> Tester: "How is the weather?"
>
> Agent: "To share your details, I need to verify you first. Please tell me your roll number and branch."
>
> Tester: "2024002"
>
> Agent: "Thank you, I have your roll number. Now please tell me your branch."
>
> Tester: "C A C, A I and M L."
>
> Agent: "Thank you Ananya Singh. You are verified. How can I help you? You can ask about eligibility, date, venue, CTC, rounds, or documents."
>
> Tester: "How is the weather today?"
>
> Agent: "Sorry, I cannot help with that. I can only answer about placement drives. Would you like a callback from the placement office?"
>
> Tester: "Yes."
>
> Agent: "No problem. I have noted a callback request for you. The placement office will call you back. Is there anything else about the drive I can help with?"

**What this call proves:** out-of-scope questions are declined plainly, no
answer is invented, and a callback from the placement office is offered
and logged (`callback` intent). It also proves verification comes first:
the same weather question asked before verification got the verify
prompt, not an answer.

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
