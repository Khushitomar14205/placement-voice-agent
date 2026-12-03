# Demo video script — Placement Drive Assistant (max 7:00)

**Status: UPDATED 3 Dec 2026 for the Exotel Voicebot path. Calls 1
(outbound English) and 3 (inbound TCS) are already finalised from real
calls — see `evidence/transcripts/TEMPLATE_5_CALLS.md`. Every call ID,
timestamp and transcript in the video must come from the real call log
(`GET /calls/{call_id}`), not from this file.**

- Total length: **7:00 maximum**. Rehearse once with a stopwatch; if a segment
  runs long, cut words from the narration, never from the live call audio.
- Record in one continuous take per segment where possible; join segments with
  a 1-second title card. Do not dub over live call audio — the evaluators need
  to hear the real agent voice, including pauses.
- On-screen text: show the live transcript (user line + agent line) as
  subtitles during every conversation segment, in the language spoken.
- Mock data only. The three friends on the phones are consenting testers on
  verified Exotel trial numbers. Their real names/numbers must NOT appear in
  the video, the repo, or the report — refer to them on screen as
  "Tester 1 / Tester 2 / Tester 3" and to the mock students they play as
  Aarav (EN), Ananya (HI) and Rohan (EN).

## Setup (do before pressing record)

1. Pull the latest code first (`git pull`, then `git log --oneline -1` —
   the silence fix must be live before you record the failure shot),
   and restart both servers after pulling.
2. Both servers running on the laptop: voicebot on port 8001
   (`python -m uvicorn app.voicebot:app --host 0.0.0.0 --port 8001`) and
   main app on port 8000 (`python -m uvicorn app.twilio_app:app --host
   0.0.0.0 --port 8000`). Check `http://localhost:8001/health` returns
   `"greeting_cached": ["en", "hi"]`.
2. ngrok running: `ngrok http 8001` (stable URL
   `https://banked-universe-sash.ngrok-free.dev`). The Exotel Voicebot
   applet in the "mietstudent1 Landing Flow" points its wss URL at that
   ngrok URL (`/stream?sample-rate=8000`), with recording ON.
3. Three verified phones, charged, on speaker, in the same room as the
   recording laptop, with their owners present and consenting. Each phone
   shows its own screen in the frame (or record the three screens as
   picture-in-picture).
4. The agent does NOT know a tester's real number — verification is by
   roll number + branch, spoken on the call. No mapping file is needed
   for the video: the greeting asks for roll number and branch, the
   tester gives them, and the agent verifies. **Never put a friend's real
   number in the repo** — mock numbers only.
5. Screen-record the laptop (terminal + browser) and film the phones.
   Have `http://localhost:8000/calls` — the call-log page — open in a tab,
   ready for the closing segment.
6. Have the failure ready to show, not improvised: one number that will
   NOT pick up (the no-answer + retry). Do not fake a failure in editing.

## Shot list

### 0:00–0:30 — Intro + architecture (30 s)

**Say (to camera, exact lines):**
> "Namaste, I am Khushi Tomar, final-year CSE AI & ML at MIET Meerut. This is
> my Placement Drive Assistant — a phone voice agent that reminds students
> about company drives and answers their questions in English and Hindi.
> Everything you will hear is a real phone call on an Exotel trial number.
> All student and drive data is mock."

**Show on screen:** `docs/architecture-diagram.png` for 10 seconds while you
say, in one sentence, the flow: "Exotel carries the call, our FastAPI
voicebot answers with a rule-based dialogue engine, Sarvam speaks and
listens, and every turn is logged to SQLite." Then cut to the terminal.

### 0:30–2:30 — Three simultaneous outbound calls (2:00)

**Say:**
> "I will trigger three outbound calls at once for the Cognizant GenC drive
> on 9 December. One trigger command per call, five calls in parallel at
> most, and no duplicates — the database blocks the same phone, drive and
> date twice."

**Do on screen:**
1. Show `data/outbound_list.csv` (5 mock students, Cognizant drive) for
   5 seconds.
2. Run the trigger three times, one after another, for the three testers
   (`POST /exotel/outbound` with each phone + roll: 2024001 Aarav,
   2024002 Ananya, 2024003 Rohan, drive `cognizant-genc`). Show the
   output: three jobs created, status dialled.
3. Split screen: terminal on the left, the three phones on the right.
   All three phones ring within seconds of each other. Each tester answers.
4. Let the agent's greeting and verification play on each phone, one after
   the other (do not talk over it):
   - Agent: "Namaste, this is the MIET placement drive assistant. May I
     have your roll number and branch, please?"
   - Tester: "2024001." / "2024002." / "2024003." then the branch.
   - Agent: "Thank you Aarav Sharma. You are verified. The next drive is
     Cognizant, GenC AI and Analytics, on 2026-12-09, 9:00 AM - 1:00 PM,
     at MIET Meerut - Main Auditorium. CTC is 4.50 LPA. You can ask me
     if you are eligible, or about rounds and documents."
5. Each tester asks one short question in the same call (see next segment
   for the full turns) and the agent answers. Then they hang up.
6. Show the terminal output / call log updating with three call IDs.

**If a phone does not answer:** do not re-record the whole segment. Keep the
no-answer in the video and say so plainly: "Tester 3 did not pick up — the
dial is logged as dialled and there is no call record, because the call
never reached the agent." That is honest evidence of the no-answer case.
Note: the automatic retry covers a failed dial (the Exotel API rejecting
the call), not an unanswered phone — the report states this exactly.

### 2:30–4:00 — English conversation + Hindi conversation (1:30)

Two full turns each, back to back, with subtitles. Use the testers from the
outbound calls (Ananya's call is the Hindi one — she says "hindi mein"
first, then asks everything in Hindi).

**English (Tester 1 / Aarav):**
- Tester: "Am I eligible for Cognizant?"
- Agent: "Yes Aarav Sharma, you are eligible for Cognizant."
- Tester: "What documents should I bring?"
- Agent: "Please bring these documents for Cognizant: Resume, College ID,
  2 passport photos, Marksheets."

**Hindi (Tester 2 / Ananya):**
- Tester: "Mujhe venue batayein."
- Agent: "Cognizant ka drive MIET Meerut - Main Auditorium mein hoga,
  2026-12-09 ko."
- Tester: "CTC kitni hai?"
- Agent: "Cognizant ki CTC 4.50 LPA hai, role GenC AI and Analytics ke liye."

**Say between the two (one line only):**
> "Same agent, same call memory — it remembers who you are, which drive
> you asked about, and which language you chose."

### 4:00–5:00 — Inbound call with verification (1:00)

**Say:**
> "Now an inbound call. The agent must verify the caller before sharing any
> personal detail."

**Do on screen:** Tester 3 dials the ExoPhone (08040270112) from their
verified phone. Show the phone dialling, then the conversation with
subtitles:
- Agent: "Namaste, this is the MIET placement drive assistant. May I have
  your roll number and branch, please?"
- Tester: "Roll 2024003, branch CSE." (Rohan)
- Agent: "Thank you Rohan Gupta. You are verified. How can I help you?
  You can ask about eligibility, date, venue, CTC, rounds, or documents."
- Tester: "When is the Cognizant drive?"
- Agent: "The Cognizant drive is on 2026-12-09, 9:00 AM - 1:00 PM."

**Say one line to camera after the call:**
> "Before that roll number and branch matched, the agent shared nothing
> personal. A wrong roll number gets: 'Sorry, that roll number and branch
> did not match our records.'"

### 5:00–6:00 — Handled failure (1:00)

**Say:**
> "Now the failure case. I will dial in and say nothing — a good voice
> agent never goes silent."

**Do on screen:** Dial the ExoPhone and stay silent. Show: after about
eight seconds of silence the agent prompts once ("Are you still there?"),
and if there is still no answer it says goodbye instead of hanging up
silently. Show the log line for the call in `GET /calls/{call_id}`
(0 turns, `outcome: failed`, `error: caller_silent`). Then say:
> "No silent failure — the agent re-prompts, then closes the call
> gracefully. The automatic retry covers a failed dial (the Exotel API
> rejecting the call, up to two retries with backoff — see
> `app/outbound.py`); an unanswered phone is logged as dialled with no
> call record, and the report states that exactly."

Pick ONE failure for the video; put the other failure modes (wrong roll
number, Sarvam unavailable) in the report only.

### 6:00–7:00 — Call log / traceability + closing (1:00)

**Say:**
> "Every call is logged. Here is the record."

**Do on screen:** open `http://localhost:8000/calls` in the browser.
Scroll slowly through at least one full call record and read out,
pointing at each field: call ID, channel (Exotel Voicebot), phone
(masked on screen — show only the last digits), student roll number,
drive, language, stage timestamps, full transcript (user + agent lines),
outcome, retry count, errors (if any), and latency per turn.

**Closing lines (to camera):**
> "Placement Drive Assistant: five parallel outbound calls, verified
> inbound, English and Hindi, and a call log for every call. All data is
> mock, all testers consented, and the code is on GitHub. Thank you."

End card (5 seconds): GitHub repo URL
`https://github.com/Khushitomar14205/placement-voice-agent`,
"Mock data only — no real student records."

## Props checklist

- [ ] Laptop with repo, both servers running (voicebot :8001, main app :8000)
- [ ] ngrok live on 8001, Exotel Voicebot applet pointing at it, recording ON
- [ ] 3 verified phones, charged, owners present and consenting
- [ ] ExoPhone number written down (do NOT show the full number on camera)
- [ ] `docs/architecture-diagram.png` open and ready
- [ ] Browser tab on `http://localhost:8000/calls` ready for the closing
- [ ] Failure pre-arranged (a no-answer number)
- [ ] Stopwatch / timer visible while recording
- [ ] Subtitle/transcript overlay ready for the conversation segments
- [ ] Recording consent from all three testers (verbal on camera is enough:
      each tester says "I consent to this test call being recorded")

## After recording

1. Export the video (max 7:00, check the duration — over 7:00 is rejected).
2. Pull the 5 call records from `GET /calls/{call_id}` and fill
   `evidence/transcripts/TEMPLATE_5_CALLS.md` — transcript text must match
   the log exactly, not your memory of the call.
3. Save the audio recordings (Exotel call recordings, only with consent)
   next to the transcripts, or note "transcript only, no audio recording"
   if a tester declined audio.
4. Re-check the report draft: replace every **[TO FILL AFTER REAL CALLS]**
   with the measured number from the log, and delete this note.
