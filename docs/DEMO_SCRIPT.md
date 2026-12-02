# Demo video script — Placement Drive Assistant (max 7:00)

**Status: DRAFT — record only after the real Twilio test calls. No call in this
script has happened yet. Every call ID, timestamp and transcript in the video
must come from the real call log (`GET /calls/{call_id}`), not from this file.**

- Total length: **7:00 maximum**. Rehearse once with a stopwatch; if a segment
  runs long, cut words from the narration, never from the live call audio.
- Record in one continuous take per segment where possible; join segments with
  a 1-second title card. Do not dub over live call audio — the evaluators need
  to hear the real agent voice, including pauses.
- On-screen text: show the live transcript (user line + agent line) as
  subtitles during every conversation segment, in the language spoken.
- Mock data only. The three friends on the phones are consenting testers on
  verified Twilio trial numbers. Their real names/numbers must NOT appear in
  the video, the repo, or the report — refer to them on screen as
  "Tester 1 / Tester 2 / Tester 3" and to the mock students they play as
  Aarav (EN), Ananya (HI) and Rohan (EN).

## Setup (do before pressing record)

1. Server running: `bash run.sh` (port 8000). `curl http://localhost:8000/health`
   returns `{"status": "ok", ...}`.
2. ngrok running: `ngrok http 8000`. `PUBLIC_BASE_URL` in `.env` set to the
   ngrok URL; Twilio number webhooks point at
   `https://<ngrok-url>/voice/inbound` and status callback at
   `https://<ngrok-url>/voice/status`.
3. Three verified phones, charged, on speaker, in the same room as the
   recording laptop, with their owners present and consenting. Each phone
   shows its own screen in the frame (or record the three screens as
   picture-in-picture).
4. **[SETUP NOTE]** The agent personalises the outbound greeting by matching
   the dialled number to `data/students.csv` (`find_student_by_phone`). A
   friend's real verified number will NOT match a mock `+91 98XXXXXXXX`
   number, so without a mapping the greeting falls back to the generic
   verification prompt ("May I have your roll number and branch?").
   To show the personalised greeting on camera, temporarily put each
   friend's verified number into a **local-only copy** of `students.csv`
   against Aarav (2024001, EN), Ananya (2024002, HI) and Rohan (2024003, EN)
   — the greeting no longer claims eligibility upfront (fixed 2 Dec after
   review: eligibility is answered only if the student asks).
   them. **Never commit that local copy** — mock numbers only in the repo.
5. Screen-record the laptop (terminal + browser) and film the phones.
   Have `http://localhost:8000/calls` — the call-log page — open in a tab,
   ready for the closing segment.
6. Have the failure ready to show, not improvised: pick ONE — (a) stop the
   Sarvam key (rename `SARVAM_API_KEY` in `.env` and restart) so the call
   falls back to Twilio `<Say>`, or (b) a no-answer number that is retried.
   Do not fake a failure in editing.

## Shot list

### 0:00–0:30 — Intro + architecture (30 s)

**Say (to camera, exact lines):**
> "Namaste, I am Khushi Tomar, final-year CSE AI & ML at MIET Meerut. This is
> my Placement Drive Assistant — a phone voice agent that reminds students
> about company drives and answers their questions in English and Hindi.
> Everything you will hear is a real phone call on a Twilio trial number.
> All student and drive data is mock."

**Show on screen:** `docs/architecture-diagram.png` for 10 seconds while you
say, in one sentence, the flow: "Twilio carries the call, our FastAPI app
answers with a rule-based dialogue engine, Sarvam speaks the reply, and every
turn is logged to SQLite." Then cut to the terminal.

### 0:30–2:30 — Three simultaneous outbound calls (2:00)

**Say:**
> "I will trigger three outbound calls at once for the Cognizant GenC drive
> on 9 December. One command, a CSV trigger list, five calls in parallel at
> most, and no duplicates — the database blocks the same phone, drive and
> date twice."

**Do on screen:**
1. Show `data/outbound_list.csv` (5 mock students, Cognizant drive) for
   5 seconds.
2. Run `python scripts/trigger_outbound.py --drive-id cognizant-genc`
   (or `POST /trigger/outbound`). Show the output: jobs created.
3. Split screen: terminal on the left, the three phones on the right.
   All three phones ring within seconds of each other. Each tester answers.
4. Let the agent's personalised greeting play on each phone, one after the
   other (do not talk over it):
   - EN (Aarav): "Hello Aarav Sharma, this is the MIET placement office. The
     Cognizant drive is on 2026-12-09, MIET Meerut - Main Auditorium, 9:00 AM - 1:00 PM. Will you be attending?
     Would you like the date, venue, or documents?"
   - HI (Ananya): "Namaste Ananya Verma, main MIET placement office se bol
     rahi hoon. Cognizant ka drive 2026-12-09 ko hai, 9:00 AM - 1:00 PM.
     Kya aap attend karenge?
     poochna hai?"
   - EN (Rohan): same English greeting, with his name.
5. Each tester asks one short question in the same call (see next segment
   for the full turns) and the agent answers. Then they hang up.
6. Show the terminal output / call log updating with three call IDs.

**If a phone does not answer:** do not re-record the whole segment. Keep the
no-answer in the video, say "Tester 3 did not pick up — the system logs it
as no-answer and retries up to two times," and show the retry in the log.
That is evidence, not a failed take.

### 2:30–4:00 — English conversation + Hindi conversation (1:30)

Two full turns each, back to back, with subtitles. Use the testers from the
outbound calls (or a fresh inbound call — say which on screen).

**English (Tester 1 / Aarav, verified by the outbound greeting):**
- Tester: "Am I eligible for Cognizant?"
- Agent: "Yes Aarav Sharma, you are eligible for Cognizant. Your branch is
  CSE-AI&ML and CGPA is 8.81, and the requirement is 6.0 CGPA."
- Tester: "What documents should I bring?"
- Agent: "Please bring these documents for Cognizant: Resume, College ID,
  2 passport photos, Marksheets."

**Hindi (Tester 2 / Ananya):**
- Tester: "Mujhe venue batayein."
- Agent: "Cognizant ka drive MIET Meerut - Main Auditorium mein hoga,
  2026-12-09 ko."
- Tester: "CTC kitni hai?"
- Agent: "Cognizant ki CTC 4.5 LPA hai, role GenC AI and Analytics ke liye."

**Say between the two (one line only):**
> "Same agent, same call memory — it remembers who you are, which drive
> you asked about, and which language you chose."

### 4:00–5:00 — Inbound call with verification (1:00)

**Say:**
> "Now an inbound call. The agent must verify the caller before sharing any
> personal detail."

**Do on screen:** Tester 3 calls the Twilio number from their verified phone.
Show the phone dialling, then the conversation with subtitles:
- Agent: "Namaste, this is the MIET placement drive assistant. May I have
  your roll number and branch, please?"
- Tester: "Roll 2024003, branch CSE." (Rohan)
- Agent: "Thank you Rohan Gupta. You are verified. You can ask about
  eligibility, date, venue, CTC, rounds, documents, or mock interview.
  Which company drive are you asking about?"
- Tester: "When is the Cognizant drive?"
- Agent: "The Cognizant drive is on 2026-12-09, 9:00 AM - 1:00 PM. Venue:
  MIET Meerut - Main Auditorium."

**Say one line to camera after the call:**
> "Before that roll number and branch matched, the agent shared nothing
> personal. A wrong roll number gets: 'Sorry, that roll number and branch
> did not match our records.'"

Optional 10-second extra (only if time allows): show a failed verification
in the simulator (`roll 2024999 branch CSE`) and the `verify_fail` reply.
If it does not fit, leave it out — the report covers it.

### 5:00–6:00 — Handled failure (1:00)

**Say:**
> "Now the failure case. I have removed the Sarvam key, so the text-to-speech
> service is down. A good voice agent never goes silent."

**Do on screen:** Make one call (inbound or outbound). The agent answers
with Twilio `<Say>` instead of the Sarvam mp3 — same words, different voice.
Show the terminal/log line that records the fallback
(`used_fallback: true` in the turn record / `GET /calls/{call_id}`).
Then say:
> "Same reply, fallback voice, call continues. If the caller says nothing
> for five seconds, the agent prompts once and then offers a callback
> instead of hanging up silently."

If you use the no-answer + retry failure instead, show: the dial, the
no-answer in the log, the retry after the backoff (5 s, then 15 s — see
`app/outbound.py`), and the second attempt. Pick ONE failure for the video;
put the other one in the report only.

### 6:00–7:00 — Call log / traceability + closing (1:00)

**Say:**
> "Every call is logged. Here is the record."

**Do on screen:** open `GET /calls` in the browser. Scroll slowly through
at least one full call record and read out, pointing at each field:
call ID, channel (phone), phone (masked on screen — show only the last
digits), student roll number, drive, language, stage timestamps, full
transcript (user + agent lines), outcome, retry count, errors (if any),
and latency per turn.

**Closing lines (to camera):**
> "Placement Drive Assistant: five parallel outbound calls, verified
> inbound, English and Hindi, and a call log for every call. All data is
> mock, all testers consented, and the code is on GitHub. Thank you."

End card (5 seconds): GitHub repo URL **[TO FILL AFTER PUSH]**,
"Mock data only — no real student records."

## Props checklist

- [ ] Laptop with repo at `~/workspace/placement-voice-agent/`, server running
- [ ] ngrok URL live, Twilio webhooks pointed at it
- [ ] 3 verified phones, charged, owners present and consenting
- [ ] Twilio number written down (do NOT show the full number on camera)
- [ ] `docs/architecture-diagram.png` open and ready
- [ ] Browser tab on `GET /calls` ready for the closing
- [ ] Failure pre-arranged (Sarvam key removed OR a no-answer number)
- [ ] Stopwatch / timer visible while recording
- [ ] Subtitle/transcript overlay ready for the conversation segments
- [ ] Recording consent from all three testers (verbal on camera is enough:
      each tester says "I consent to this test call being recorded")

## After recording

1. Export the video (max 7:00, check the duration — over 7:00 is rejected).
2. Pull the 5 call records from `GET /calls/{call_id}` and fill
   `evidence/transcripts/TEMPLATE_5_CALLS.md` — transcript text must match
   the log exactly, not your memory of the call.
3. Save the audio recordings (Twilio call recordings, only with consent)
   next to the transcripts, or note "transcript only, no audio recording"
   if a tester declined audio.
4. Re-check the report draft: replace every **[TO FILL AFTER REAL CALLS]**
   with the measured number from the log, and delete this note.
