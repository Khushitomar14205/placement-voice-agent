# Demo video script — Placement Drive Assistant (max 7:00)

**Status: REVISED 3 Dec 2026 — dashboard-recording version. No phones
are filmed live: the friends are remote, so every call is shown from
its Exotel dashboard recording (audio) with the `localhost:8000/calls`
transcript on screen. Everything you hear is still a real phone call
on an Exotel trial number — a recording of it, played back. Calls 1
(outbound English), 3 (inbound TCS) and 4 (inbound out-of-scope +
callback) are already finalised from real calls — see
`evidence/transcripts/TEMPLATE_5_CALLS.md`. Every call ID, timestamp
and transcript in the video must come from the real call log
(`GET /calls/{call_id}`), not from this file.**

- Total length: **7:00 maximum**. Rehearse once with a stopwatch; if a segment
  runs long, cut words from the narration, never from the call audio.
- Record the laptop screen only (Win+G, or OBS Studio). Do not dub over
  call audio — the evaluators need to hear the real agent voice,
  including pauses.
- Two ways to get call audio into the video. Simplest: play the Exotel
  dashboard recording while screen-recording — the recorder captures the
  laptop's audio. Cleanest (recommended for the conversation segments):
  download the audio from Exotel (Calls > Inbox > the call > download)
  and lay it over the transcript in the editor (Clipchamp or CapCut).
- On-screen text: show the transcript (user line + agent line) as
  subtitles during every conversation segment, in the language spoken.
  The subtitles come from `GET /calls/{call_id}`, not from memory.
- **Privacy: the Exotel dashboard shows real phone numbers. Blur them
  in the editor before submitting** (or zoom/crop so only the call rows
  show). Mock data only. The testers are consenting friends on verified
  Exotel trial numbers. Their real names/numbers must NOT appear in the
  video, the repo, or the report — refer to them on screen as
  "Tester 1 / Tester 2" and to the mock students they play as
  Aarav (EN) and Ananya (HI).

## Setup (do before pressing record)

1. Pull the latest code first (`git pull`, then `git log --oneline -1` —
   it must show `bdf12e0`, the silence fix), and restart both servers
   after pulling. The failure shot needs this fix live, or the
   re-prompt will not fire on the call.
2. Both servers running on the laptop: voicebot on port 8001
   (`python -m uvicorn app.voicebot:app --host 0.0.0.0 --port 8001`) and
   main app on port 8000 (`python -m uvicorn app.twilio_app:app --host
   0.0.0.0 --port 8000`). Check `http://localhost:8001/health` returns
   `"greeting_cached": ["en", "hi"]`.
3. ngrok running: `ngrok http 8001` (stable URL
   `https://banked-universe-sash.ngrok-free.dev`). The Exotel Voicebot
   applet in the "mietstudent1 Landing Flow" points its wss URL at that
   ngrok URL (`/stream?sample-rate=8000`), with recording ON.
4. The three parallel calls are already planned, one per trigger:
   your number for Cognizant (roll 2024002, Ananya — you answer, in
   Hindi), your number for HCLTech (roll 2024002 — rings unanswered
   while you are on the Cognizant call), and Mohit's number for TCS
   (roll 2024001, Aarav — he answers). The two calls to your number
   MUST be for different drives, or the second is blocked as a
   duplicate and never rings.
5. Have these browser tabs ready: the Exotel dashboard (Calls > Inbox),
   `http://localhost:8000/calls` (the call-log page), and
   `docs/architecture-diagram.png`.
6. Have the failure ready to show, not improvised: the silence call
   (pick up, say nothing — re-done after pulling `bdf12e0`) and the
   unanswered HCLTech dial from the parallel shot. Do not fake a failure
   in editing.

## Shot list

### 0:00–0:30 — Intro + architecture (30 s)

**Say (to camera, exact lines):**
> "Namaste, I am Khushi Tomar, final-year CSE AI & ML at MIET Meerut. This is
> my Placement Drive Assistant — a phone voice agent that reminds students
> about company drives and answers their questions in English and Hindi.
> Everything you will hear is the recording of a real phone call on an
> Exotel trial number. All student and drive data is mock."

**Show on screen:** `docs/architecture-diagram.png` for 10 seconds while you
say, in one sentence, the flow: "Exotel carries the call, our FastAPI
voicebot answers with a rule-based dialogue engine, Sarvam speaks and
listens, and every turn is logged to SQLite." Then cut to the terminal.

### 0:30–2:30 — Three simultaneous outbound calls (2:00)

**Say:**
> "I will trigger three outbound calls at once. One trigger command per
> call, five calls in parallel at most, and no duplicates — the database
> blocks the same phone, drive and date twice. My friends are not in this
> room, so I will show the calls from the Exotel dashboard recordings."

**Do on screen:**
1. Show `data/outbound_list.csv` (mock students) for 5 seconds.
2. Run the trigger three times, one after another (screen-record this —
   this is the moment "three at once" is visible):
   - your number, drive `cognizant-genc`, roll `2024002` (Ananya — you answer, in Hindi)
   - your number, drive `hcltech-get`, roll `2024002` (rings unanswered)
   - Mohit's number, drive `tcs-nqt`, roll `2024001` (Aarav — he answers)
   Show the output: three jobs created, status dialled.
3. Switch to the Exotel dashboard (Calls > Inbox): show the three call
   records with the same start times — that is the proof they went out
   together. Play the audio recording of the Cognizant call (your Hindi
   call) with the transcript from `GET /calls/{call_id}` on screen:
   - Agent: "Namaste, this is the MIET placement drive assistant. May I
     have your roll number and branch, please?"
   - Tester: "2024002." then the branch, spelled out.
   - Agent: "Thank you Ananya Singh. You are verified. The next drive is
     Cognizant, GenC AI and Analytics, on 2026-12-09, 9:00 AM - 1:00 PM,
     at MIET Meerut - Main Auditorium. CTC is 4.50 LPA. You can ask me
     if you are eligible, or about rounds and documents."
4. Play a few seconds of the TCS call audio (Mohit as Aarav) the same way.

**The unanswered one:** do not hide it — say so plainly, pointing at the
dashboard: "The HCLTech call to my number rang while I was on the
Cognizant call, so it went unanswered — the dial is logged as dialled
and there is no call record, because the call never reached the agent."
That is honest evidence of the no-answer case. Note: the automatic
retry covers a failed dial (the Exotel API rejecting the call), not an
unanswered phone — the report states this exactly.

### 2:30–4:00 — English conversation + Hindi conversation (1:30)

Two full turns each, back to back, with subtitles. Play the dashboard
audio for each call with the transcript from the log on screen. Use the
actual turns from the log — the lines below are the shape of the
exchange, not a script to dub over the audio.

**English (Mohit as Aarav, TCS call):**
- Tester: "Am I eligible for TCS?"
- Agent: "Yes Aarav Sharma, you are eligible for TCS."
- Tester: "What documents should I bring?"
- Agent: "Please bring these documents for TCS: Resume, College ID,
  2 passport photos, Marksheets."

**Hindi (you as Ananya, Cognizant call — say "hindi mein" first, then
ask everything in Hindi):**
- Tester: "Mujhe venue batayein."
- Agent: "Cognizant ka drive MIET Meerut - Main Auditorium mein hoga,
  2026-12-09 ko."
- Tester: "CTC kitni hai?"
- Agent: "Cognizant ki CTC 4.50 LPA hai, role GenC AI and Analytics ke liye."

**Say between the two (one line only):**
> "Same agent, same call memory — it remembers who you are, which drive
> you asked about, and which language you chose."

### 4:00–5:00 — Inbound call with verification (1:00)

Use the inbound TCS call that is already recorded (Call 3,
`58c84eecb06ecfda0688fb0afc111ac3`, 3 Dec 2026, 12:39 IST) — no need to
re-record a live dial. Play its dashboard audio with the transcript on
screen.

**Say:**
> "Now an inbound call. The agent must verify the caller before sharing any
> personal detail. This is the recording of the inbound call I made."

**Show on screen (exact turns from the log):**
- Agent: "Namaste, this is the MIET placement drive assistant. May I have
  your roll number and branch, please?"
- Tester: "2024002." then "PSC AI and ML." (STT heard CSE as PSC — the
  agent still verified her)
- Agent: "Thank you Ananya Singh. You are verified. How can I help you?
  You can ask about eligibility, date, venue, CTC, rounds, or documents."
- Tester: "When is the TCS drive?"
- Agent: "The TCS drive is on 2026-12-12, 10:00 AM - 2:00 PM."
- Tester: "What is the CTC?"
- Agent: "The CTC for TCS is 3.60 LPA for the Ninja role."
- Tester: "Okay, thank you." / Agent asks about attendance / Tester: "No."
  → the agent records a decline.

**Say one line to camera after the call:**
> "Before that roll number and branch matched, the agent shared nothing
> personal. A wrong roll number gets: 'Sorry, that roll number and branch
> did not match our records.'"

### 5:00–6:00 — Handled failure (1:00)

Use the silence call that is already recorded (call `677e74b3`,
3 Dec 2026, 12:57 IST) — no re-take. Play its dashboard audio with
the log on screen, and state honestly what happened:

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
parallel shot: "The Cognizant dial in the parallel calls went
unanswered — logged as dialled, no call record. The automatic retry
covers a failed dial (the Exotel API rejecting the call, up to two
retries with backoff — see `app/outbound.py`); an unanswered phone is
logged as dialled with no call record, and the report states that
exactly."

Pick ONE failure for the video; put the other failure modes (wrong roll
number, Sarvam unavailable) in the report only.

### 6:00–7:00 — Call log / traceability + closing (1:00)

**Say:**
> "Every call is logged. Here is the record."

**Do on screen:** open `http://localhost:8000/calls` in the browser
beside the Exotel dashboard. Scroll slowly through at least one full
call record and read out, pointing at each field: call ID, channel
(Exotel Voicebot), phone (masked on screen — show only the last digits),
student roll number, drive, language, stage timestamps, full transcript
(user + agent lines), outcome, retry count, errors (if any), and latency
per turn. Point at the matching record in the Exotel dashboard and say:
"Same call, same time — the dashboard proves it went through Exotel,
the log holds the transcript."

**Closing lines (to camera):**
> "Placement Drive Assistant: five parallel outbound calls, verified
> inbound, English and Hindi, and a call log for every call. All data is
> mock, all testers consented, and the code is on GitHub. Thank you."

End card (5 seconds): GitHub repo URL
`https://github.com/Khushitomar14205/placement-voice-agent`,
"Mock data only — no real student records."

## Props checklist

- [ ] Laptop with repo, both servers running (voicebot :8001, main app :8000)
- [ ] Pulled the latest code (`git log --oneline -1` shows `bdf12e0`) and restarted both servers
- [ ] ngrok live on 8001, Exotel Voicebot applet pointing at it, recording ON
- [ ] Screen recorder ready (Win+G or OBS Studio) — laptop screen only, no phones filmed
- [ ] Exotel dashboard logged in (Calls > Inbox), call audio downloadable/playable
- [ ] Browser tab on `http://localhost:8000/calls` ready for the closing
- [ ] `docs/architecture-diagram.png` open and ready
- [ ] The 3 parallel triggers ready to run back to back (your Cognizant, your HCLTech, Mohit's TCS)
- [ ] Silence call re-done after the fix (for the failure shot)
- [ ] Stopwatch / timer visible while recording
- [ ] Subtitle/transcript overlay ready for the conversation segments (from the log, not memory)
- [ ] Phone numbers blurred in the edit before submitting
- [ ] Recording consent from both testers (verbal on camera is enough:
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
