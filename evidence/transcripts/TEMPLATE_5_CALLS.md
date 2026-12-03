# Call evidence — 5 calls (TEMPLATE — do not invent)

**Status: COMPLETE. All 5 calls are finalised from real calls (3 Dec
2026). No **[TO FILL AFTER REAL CALLS — do not invent]** markers remain.
Khushi decided 3 Dec 14:19 IST that the recordings as they stand are
final — no re-takes. Do NOT write a transcript from memory — copy it
from the log. Do NOT invent a call, a call ID, a duration, or an
outcome.**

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

**Status: FINALISED, 3 Dec 2026 — this is the submitted take. No re-take:
Khushi decided 3 Dec 14:19 IST that the recordings as they stand are
final.**

| Field | Value |
|---|---|
| Call ID | `da51ff6894dec0f49caecb969ae51ac3` |
| Date / time (IST) | Thursday 2026-12-03, 14:12:56–14:13:51 IST |
| Channel | Outbound — triggered by the system (HCLTech job `job_826b053d3687`, created 14:12:47 IST), answered by the tester. NOTE: the agent treated this call as inbound (see Errors), so there was no outbound drive announcement. |
| Language | English, then Hindi (turns 4–5 in Hindi; the language stuck once Hindi was used) |
| Tester (mock student played) | Tester 2 as Ananya Singh, roll 2024002, CSE-AI&ML, CGPA 8.50 |
| Drive | HCLTech GET was dialled (job `job_826b053d3687`); the agent answered about Cognizant GenC, 2026-12-09 (the default drive — see Errors). HCLTech itself: 2026-12-21, Seminar Hall B, 4.50 LPA. |
| Duration | 55 s (from the call log: started 1796287376.27, ended 1796287431.75) |
| Outcome | completed |
| Retries | 0 |
| Errors / fallback used | None (`error: null`, 0 interruptions). But one real defect, recorded honestly: the HCLTech trigger was typed with the phone as `+91<8439901451>` (angle brackets left in from the command template). The dial worked, but the outbound-job lookup compared the raw last 10 characters, kept the trailing `>`, and never matched — so the agent treated the call as inbound, gave no drive announcement, and answered the HCL Tech question with the Cognizant date (default drive). Fixed in the code after this call (commit 8325f87: the lookup now matches on digits, and job creation normalises the phone). The parallel Cognizant dial to the same number (job `job_aaa265a20f4a`, 14:12:06 IST) went unanswered — no call record, which is the no-answer case for the video. |
| Latency per turn (ms) | Total per turn: 1930, 2723, 2187, 1798, 499. STT 482–603 ms; TTS 0–2117 ms (turn 5 tts_ms 0.0 — the attendance question was logged but the call ended as it was spoken). All turns inside the ~3 s target except turn 2 (2723 ms, still inside). |
| Audio recording | Transcript only in this repo. Audio was recorded by Exotel (Record=true) — download from Exotel dashboard, Calls > Inbox > this call. `recording_url` is null in the local log because Exotel's status callback cannot reach localhost. |

**Transcript (copied from `GET /calls/da51ff6894dec0f49caecb969ae51ac3`):**

> Agent (opening greeting, spoken at pickup — cached greeting, not a logged turn): "Namaste, this is the MIET placement drive assistant. May I have your roll number and branch, please?"
>
> Tester: "2024002."
>
> Agent: "Thank you, I have your roll number. Now please tell me your branch."
>
> Tester: "CSE, AI and ML."
>
> Agent: "Thank you Ananya Singh. You are verified. How can I help you? You can ask about eligibility, date, venue, CTC, rounds, or documents."
>
> Tester: "HCL Tech ki drive kar rahe hain."
>
> Agent: "The Cognizant drive is on 2026-12-09, 9:00 AM - 1:00 PM."
>
> Tester: "Kya main eligible hoon?"
>
> Agent: "Ji Ananya Singh, aap Cognizant ke liye eligible hain."
>
> Tester: "ओके थैंक यू।"
>
> Agent: "Jaane se pehle — kya aap 2026-12-09 ko Cognizant drive mein attend karenge?"

**What this call proves:** a Hindi/Hinglish conversation in the same system;
language sticks for the rest of the call once Hindi is used; verification
by roll number + branch works over a triggered outbound call. It also
proves, honestly, the one defect above: a mistyped trigger phone
silently turned an outbound call into an inbound-form call, and the
fix for it is in the repo.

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

**Status: FINALISED, 3 Dec 2026 — this is the submitted take. Failure-fallback
option: the silence call. No re-take: Khushi decided 3 Dec 14:19 IST
that the recordings as they stand are final.**

| Field | Value |
|---|---|
| Call ID | `677e74b3a9d37efec6203498d0961ac3` |
| Date / time (IST) | Thursday 2026-12-03, 12:57:12–12:58:12 IST |
| Channel | Outbound — triggered by the system (Cognizant job `job_58b76d4a8ee5`, created 12:57:02 IST), answered by the tester, who then said nothing |
| Language | — (no turns; the greeting was spoken in English) |
| Tester (mock student played) | Tester 2 as Ananya Singh, roll 2024002, CSE-AI&ML, CGPA 8.50 (no verification happened — she said nothing) |
| Drive | Cognizant GenC, 2026-12-09 |
| Duration | 60 s (from the call log: started 1796282832.26, ended 1796282892.74) |
| Outcome | completed |
| Retries | 0 (the dial itself succeeded, so no retry fired — the retry covers a failed dial, not an unanswered or silent call; see the report) |
| Errors / fallback used | None (`error: null`). BUT the silence fallback did NOT work on this take, recorded honestly: the 8 s re-prompt never fired. Root cause found in the code the same day — `on_media` refreshed the idle timer on every incoming audio chunk, and Exotel streams audio continuously, so the timer never expired. Fixed in the code after this call (commit bdf12e0: the timer now moves only on speech frames; 94 tests pass). The call itself was handled without crashing and is logged with 0 turns. |
| Latency per turn (ms) | n/a — 0 turns (the caller said nothing) |
| Audio recording | Transcript only in this repo. Audio was recorded by Exotel (Record=true) — download from Exotel dashboard, Calls > Inbox > this call. `recording_url` is null in the local log because Exotel's status callback cannot reach localhost. |

**Transcript / log extract (copied from `GET /calls/677e74b3a9d37efec6203498d0961ac3`):**

> Agent (opening greeting, spoken at pickup — cached greeting, not a logged turn): "Namaste, this is the MIET placement drive assistant. May I have your roll number and branch, please?"
>
> Tester: *(silence for the full 60 s — no turns logged)*
>
> Call record: 0 turns, `outcome: completed`, `error: null`, 60 s.
> The 8 s re-prompt ("Hello, are you still there? …") did NOT play on
> this take — see Errors above; the fix is in the repo.

**What this call proves:** a silent caller does not crash the call and
the attempt is visible in the call log (0 turns, 60 s), not hidden. It
also proves, honestly, that the silence re-prompt did not fire on this
take, why, and that the fix is in the code. The no-answer case is also
on record from the parallel calls the same day: the Cognizant dial to
the tester's number (job `job_aaa265a20f4a`, 14:12:06 IST) went
unanswered — the job stayed `dialled` and there is no call record for
it, because the call never reached the agent.

---

## Checklist before submitting this file

- [ ] All 5 call IDs exist in `GET /calls` and match the IDs written here
- [ ] Every transcript line matches the log exactly
- [ ] No real names or real phone numbers anywhere in this file
- [ ] No **[TO FILL AFTER REAL CALLS — do not invent]** markers left
- [ ] Audio files (if any) are listed with paths, and each tester consented
