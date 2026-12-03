# Presentation script — the four charts in the report

**How to use this:** about 4 minutes total. Say it in your own words —
these are lines to rehearse, not to memorise word-for-word. Point at
each box as you name it. Every number below is from the real calls and
the report — nothing is invented.

## Opening (15 seconds)

"These four charts are the whole system. Figure 1 is the architecture
— how a call flows. Figures 2 and 3 are the two workflows — outbound
and inbound. Figure 4 is what happens when things go wrong. Everything
here ran on real phone calls on 3rd December."

## Figure 1 — Architecture (about 1 minute)

"Start on the left. The student dials our Exotel number. Exotel's
Voicebot opens a WebSocket to our server — that is the navy line, the
live voice path. The audio comes in as raw PCM, 8 kilohertz. Inside our
FastAPI service, three things happen in order. First, the VAD — voice
activity detection — finds where the student stops speaking: about 700
milliseconds of silence, or 15 seconds maximum. Second, Sarvam Saaras
version 4 turns the speech into text. Third, the rule-based dialogue
engine decides the answer from our mock data — no language model, so it
cannot invent a drive fact. Then Sarvam Bulbul speaks the reply back,
and the audio goes back through the same WebSocket to the caller.

Two more boxes matter. The greeting cache: the two greetings are made
before the call, because Exotel closes the session if we do not answer
within 10 seconds — on a live call our greeting arrived in 1.9 seconds.
And the SQLite call log at the bottom: every turn is written there, and
we read it back through GET /calls.

The dashed lines are the fallbacks. Orange is DTMF — the keypad flow,
same dialogue engine, if speech is unavailable. Grey is the Twilio code
— it exists, but it was never used for a live call. And Gemini is not
used in version 1."

## Figure 2 — Outbound workflow (about 45 seconds)

"This is the outbound call, from the trigger to the log. It starts with
POST /exotel/outbound — phone, drive, and roll number. First check: is
this phone, drive and date already in the database? If yes, the UNIQUE
constraint blocks it — no duplicate calls, ever. Then the semaphore:
maximum five calls at once. The dial request goes to Exotel. If Exotel
rejects the dial, we retry twice — wait five seconds, then fifteen —
and then log it as failed. If the student answers, the WebSocket opens
and the cached greeting plays. Then verification: roll number and branch
must both match, or no personal details are shared. Then the agent
announces the drive — date, venue, slot, CTC — answers questions, and
at the end asks if they will attend. Every step is written to SQLite."

## Figure 3 — Inbound workflow (about 45 seconds)

"This is the inbound call — the student calls us. Same greeting, same
verification first: nothing personal is shared until the roll number and
branch match. Then the student asks a question, in English, Hindi, or
Hinglish. If it is in scope — eligibility, date, venue, CTC, rounds,
documents — the answer comes from the drive data or the FAQ, in the
caller's language. If it is out of scope, like the weather, the agent
declines plainly and offers a callback — that is what happened in Call
4. The caller, the drive, and the language are remembered for the whole
call, so a follow-up question like 'am I eligible?' is answered about
the same drive. When they hang up, the transcript, outcome and latency
are written to the log."

## Figure 4 — Silence, interruption and fallback (about 45 seconds)

"This is what happens when the call does not go smoothly. If the caller
speaks for at least 300 milliseconds while the agent is speaking, the
agent stops and listens — that is barge-in. Line noise and a short
'hmm' do not interrupt, because 300 milliseconds of real speech is
needed. If there is 700 milliseconds of silence, or the utterance hits
the 15-second cap, the turn closes and goes to STT and TTS. If there is
no speech for 8 seconds, the agent prompts once — 'Hello, are you
still there?' — and then says goodbye. I have to be honest here: on the
recorded silence call, Call 5, that re-prompt did not fire — the idle
timer was being reset by the incoming audio. The fix is in the code,
and the report says exactly what happened. And if the voice path is
unusable, the keypad DTMF flow takes over with the same dialogue
engine. The automatic switch to DTMF when Sarvam is slow is proposed,
not built — I am not claiming it as done."

## Tech stack table (15 seconds, optional)

"One line on the stack: Exotel Voicebot carries the call, Python and
FastAPI run the service on port 8001 behind ngrok, Sarvam does
speech-to-text and text-to-speech in English and Hindi, and SQLite
holds the log."

## Closing (10 seconds)

"So: one live path, two fallbacks, every turn logged, and every failure
in the report with its fix. That is the system."
