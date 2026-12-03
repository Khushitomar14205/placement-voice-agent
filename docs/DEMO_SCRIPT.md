# Demo video script — Placement Drive Assistant (max 7:00)

**Status: FINAL, 3 Dec 2026. All 5 evidence calls are recorded and
finalised — no live calls are needed for this video. The video is
assembled from the call audio files (mp3) + screen recordings of the
call log, the Exotel dashboard, and the architecture diagram. Every
call ID, timestamp and transcript below comes from the real call log
(`GET /calls/{call_id}`) and `evidence/transcripts/TEMPLATE_5_CALLS.md`,
not from memory. Do not dub over call audio — the evaluators need to
hear the real agent voice, including pauses.**

- Total length: **7:00 maximum**. Aim for ~6:30 so you have margin.
  Rehearse once with a stopwatch; if a segment runs long, cut words
  from the narration, never from the call audio.
- The friends are remote and not in the room — no phones are filmed
  live. Every call is shown from its recording (the mp3 files) with the
  transcript on screen as subtitles.
- **Privacy: the call log and the Exotel dashboard show real phone
  numbers. Blur them in the editor before submitting** (or zoom/crop so
  only the call rows show). Mock data only. The testers are consenting
  friends on verified Exotel trial numbers. Their real names/numbers
  must NOT appear in the video, the repo, or the report — refer to them
  on screen as "Tester 1 / Tester 2" and to the mock students they play
  as Ananya (HI) and Nandini (HI).

## How to make it (do this first)

**Tools (all free):** OBS Studio for screen recording (screen + your
microphone for narration), and Clipchamp (built into Windows 11) or
CapCut for editing. If OBS feels heavy, Win+G (Xbox Game Bar) records
the screen — but it cannot record your voice and the laptop audio in
one take as cleanly, so OBS is recommended.

**Method (cleanest):**
1. Rename the 6 audio files to match the calls (see the list in "Audio
   files" below) and put them in one folder with the video project.
2. Record the screen parts in OBS, one segment at a time, narrating as
   you go: the architecture diagram, the call-log page, the Exotel
   dashboard. Speak the lines in this script — do not read them
   word-for-word off the page; one natural take each is enough.
3. In the editor, lay each call's mp3 under its segment and add the
   transcript as subtitles (copy the lines from this script — they are
   the exact log lines). Keep the agent's pauses; do not speed the
   audio up.
4. Blur every real phone number on screen (call-log page and dashboard).
5. Export and check the duration — over 7:00 is rejected. Aim for 6:30.

**Simpler alternative (one take):** record everything in OBS in a
single pass — screen + microphone — playing each mp3 live while you
narrate. It is faster but harder to fix a mistake; the edited version
above is recommended.

## Audio files (rename the mp3s to these names first)

| File you have | Rename to | Call | Length |
|---|---|---|---|
| Recording1.mp3 (91 s) | `Call1_Outbound_English.mp3` | 1 — outbound English | 93 s in the log |
| rcording2.mp3 (54 s) | `Call2_Outbound_Hindi.mp3` | 2 — outbound Hindi | 55 s in the log |
| recording3.mp3 (83 s) | `Call3_Inbound_TCS.mp3` | 3 — inbound TCS | 84 s in the log |
| recording5.mp3 (65 s) | `Call4_OutOfScope_Callback.mp3` | 4 — out-of-scope + callback | 67 s in the log |
| recording-4.mp3 (59 s) | `Call5_Silence_Failure.mp3` | 5 — silence / failure | 60 s in the log |
| recording-6.mp3 (71 s) | `Extra_Parallel_TCS_Call.mp3` | Extra — Mohit's TCS call as Nandini | 72 s in the log |

(The mp3s are 1–2 s shorter than the log durations — the recording
trims the edges. That is normal.)

## Setup (do before pressing record)

1. Have these ready on screen: `docs/architecture-diagram.png`,
   `http://localhost:8000/calls` (the call-log page — both servers
   running on the laptop: voicebot :8001, main app :8000), and the
   Exotel dashboard (Calls > Inbox). No new calls are needed; the log
   already holds all 5 calls.
2. Have the 6 renamed mp3s in the editor, with the transcript lines
   from this script as subtitles.
3. Have the GitHub repo open for the closing shot:
   `https://github.com/Khushitomar14205/placement-voice-agent`.

## Shot list

### 0:00–0:30 — Intro + architecture (30 s)

**Say (to camera, exact lines):**
> "Namaste, I am Khushi Tomar, final-year CSE AI & ML at MIET Meerut.
> This is my Placement Drive Assistant — a phone voice agent that
> reminds students about company drives and answers their questions in
> English and Hindi. Everything you will hear is the recording of a
> real phone call on an Exotel trial number. All student and drive data
> is mock, and both testers consented to these calls being recorded."

**Show on screen:** `docs/architecture-diagram.png` for 10 seconds while
you say, in one sentence, the flow: "Exotel carries the call, our
FastAPI voicebot answers with a rule-based dialogue engine, Sarvam
speaks and listens, and every turn is logged to SQLite." Then cut to
the call log.

### 0:30–2:30 — Three simultaneous outbound calls (2:00)

**Say:**
> "At 14:12 today I triggered three outbound calls at once — one
> trigger command per call, five in parallel at most, and no
> duplicates, because the database blocks the same phone, drive and
> date twice. Here is the log."

**Do on screen:** show `http://localhost:8000/calls` and point at the
three jobs, all created within 41 seconds of each other:
- `job_aaa265a20f4a` — Cognizant, your number, 14:12:06 IST
- `job_d47f1cdb7c28` — TCS, Mohit's number, 14:12:28 IST
- `job_826b053d3687` — HCLTech, your number, 14:12:47 IST
Then point at the two voicebot call records that came from them:
- `da51ff6894` — your HCLTech call, answered, 14:12:56–14:13:51 IST
- `6d89c10a` — Mohit's TCS call, answered, 14:12:45–14:13:57 IST

**Play the audio** (with subtitles from the log):
- `Call2_Outbound_Hindi.mp3` — your HCLTech call, about 30 seconds of
  it: the greeting, verification ("2024002." → "CSE, AI and ML." →
  "Thank you Ananya Singh. You are verified."), then the Hindi question
  "Kya main eligible hoon?" → "Ji Ananya Singh, aap Cognizant ke liye
  eligible hain."
- `Extra_Parallel_TCS_Call.mp3` — Mohit's TCS call as Nandini, about
  15 seconds: the verification and one TCS answer.

**Say, plainly (do not hide it):**
> "The Cognizant call to my number went unanswered — the job stayed
> dialled and there is no call record, because the call never reached
> the agent. And one honest defect: the HCLTech trigger was typed with
> angle brackets in the phone number, so the agent treated that call as
> inbound and gave no drive announcement. The fix is in the code, and
> the report states exactly what happened. The automatic retry covers
> a failed dial, not an unanswered phone."

### 2:30–4:00 — English conversation + Hindi conversation (1:30)

Two exchanges, back to back, with subtitles. Play the mp3 audio for
each with the exact log lines on screen.

**English — Call 1, `Call1_Outbound_English.mp3` (outbound, verified):**
- Agent: "Namaste, this is the MIET placement drive assistant. May I
  have your roll number and branch, please?"
- Tester: "2024002."
- Agent: "Thank you, I have your roll number. Now please tell me your
  branch."
- Tester: "C A C A I and M L." (STT heard CSE as CACA — the agent
  still verified her)
- Agent: "Thank you Ananya Singh. You are verified. The next drive is
  Cognizant, GenC AI and Analytics, on 2026-12-09, 9:00 AM - 1:00 PM,
  at MIET Meerut - Main Auditorium. CTC is 4.50 LPA."
- Tester: "Am I eligible?"
- Agent: "Yes Ananya Singh, you are eligible for Cognizant."

**Hindi — Call 2, `Call2_Outbound_Hindi.mp3` (same call as the parallel
shot — play the Hindi turns here):**
- Tester: "HCL Tech ki drive kar rahe hain."
- Agent: "The Cognizant drive is on 2026-12-09, 9:00 AM - 1:00 PM."
- Tester: "Kya main eligible hoon?"
- Agent: "Ji Ananya Singh, aap Cognizant ke liye eligible hain."
- Tester: "ओके थैंक यू।"
- Agent: "Jaane se pehle — kya aap 2026-12-09 ko Cognizant drive mein
  attend karenge?"

**Say between the two (one line only):**
> "Same agent, same call memory — it remembers who you are, which
> drive you asked about, and which language you chose."

### 4:00–5:00 — Inbound call with verification (1:00)

Use Call 3, `Call3_Inbound_TCS.mp3` (`58c84eec`, 3 Dec 2026, 12:39 IST).
Play its audio with the transcript on screen.

**Say:**
> "Now an inbound call. The agent must verify the caller before
> sharing any personal detail. This is the recording of the inbound
> call I made."

**Show on screen (exact turns from the log):**
- Agent: "Namaste, this is the MIET placement drive assistant. May I
  have your roll number and branch, please?"
- Tester: "2024002." then "PSC AI and ML." (STT heard CSE as PSC —
  the agent still verified her)
- Agent: "Thank you Ananya Singh. You are verified. How can I help
  you? You can ask about eligibility, date, venue, CTC, rounds, or
  documents."
- Tester: "When is the TCS drive?"
- Agent: "The TCS drive is on 2026-12-12, 10:00 AM - 2:00 PM."
- Tester: "Am I eligible for TCA?"
- Agent: "Yes Ananya Singh, you are eligible for TCS."
- Tester: "What is the CTC?"
- Agent: "The CTC for TCS is 3.60 LPA for the Ninja role."
- Tester: "Okay, thank you." → the agent asks about attendance →
  Tester: "No." → the agent records a decline.

**Say one line to camera after the call:**
> "Before that roll number and branch matched, the agent shared
> nothing personal. A wrong roll number gets: 'Sorry, that roll
> number and branch did not match our records.'"

### 5:00–6:00 — Handled failure (1:00)

Use Call 5, `Call5_Silence_Failure.mp3` (`677e74b3`, 3 Dec 2026,
12:57 IST). Play the first ~10 seconds (the greeting), then cut to
the log — do not play 60 seconds of silence.

**Say:**
> "Now the failure case. I picked up and said nothing for sixty
> seconds — a good voice agent never goes silent."

**Do on screen:** show the log line for the call in
`GET /calls/677e74b3a9d37efec6203498d0961ac3` (0 turns, 60 s,
`outcome: completed`, `error: null`). Then say, plainly:
> "The call was logged with zero turns and ended cleanly — but I have
> to be honest: the eight-second re-prompt did not fire on this take.
> The idle timer was being reset by the incoming audio stream, so the
> agent waited instead of prompting. The fix is in the code — the
> timer now moves only on speech — but this recording is the one
> taken, and the report states exactly what happened."
Then point at the dashboard and add the no-answer case from the
parallel shot: "The Cognizant dial went unanswered — logged as
dialled, no call record. The automatic retry covers a failed dial
(the Exotel API rejecting the call, up to two retries with backoff);
an unanswered phone is logged as dialled with no call record, and the
report states that exactly."

### 6:00–7:00 — Call log / traceability + closing (1:00)

**Say:**
> "Every call is logged. Here is the record."

**Do on screen:** open `http://localhost:8000/calls` in the browser
beside the Exotel dashboard. Scroll slowly through at least one full
call record and read out, pointing at each field: call ID, channel
(Exotel Voicebot), phone (blurred on screen), student roll number,
drive, language, stage timestamps, full transcript (user + agent
lines), outcome, retry count, errors (if any), and latency per turn.
Point at the matching record in the Exotel dashboard and say: "Same
call, same time — the dashboard proves it went through Exotel, the
log holds the transcript." Then add one line: "A fifth call, not
shown in full here, asked about the weather — the agent declined it
plainly and offered a callback. That transcript is in the submission."

**Closing lines (to camera):**
> "Placement Drive Assistant: three simultaneous outbound calls,
> verified inbound, English and Hindi, and a call log for every call.
> All data is mock, all testers consented, and the code is on GitHub.
> Thank you."

End card (5 seconds): GitHub repo URL
`https://github.com/Khushitomar14205/placement-voice-agent`,
"Mock data only — no real student records."

## Props checklist

- [ ] The 6 renamed mp3s in one folder with the video project
- [ ] Laptop with repo, both servers running (voicebot :8001, main app :8000)
- [ ] Screen recorder ready (OBS Studio recommended; Win+G works)
- [ ] Editor ready (Clipchamp or CapCut) with subtitles from this script
- [ ] Exotel dashboard logged in (Calls > Inbox) for the closing shot
- [ ] Browser tab on `http://localhost:8000/calls` ready for the closing
- [ ] `docs/architecture-diagram.png` open and ready
- [ ] Stopwatch / timer visible while recording
- [ ] Phone numbers blurred in the edit before submitting
- [ ] Consent stated on camera in the intro (both testers consented)

## After recording

1. Export the video (max 7:00 — aim for ~6:30; check the duration,
   over 7:00 is rejected).
2. Watch it once through: every call ID, timestamp and transcript line
   must match the log; no real phone number visible anywhere.
3. Upload it (YouTube unlisted, or Google Drive with a share link) and
   put the link in the submission email.
4. Email `tpo@miet.ac.in` before 4 Dec 2026, 07:00 AM IST, subject
   "AIML Voice Agent - RollNumber - Full Name" (your roll number goes
   in the subject), with: the GitHub link, the video link, the 5
   recordings, the architecture diagram, and the report PDF (6 pages
   or fewer).
