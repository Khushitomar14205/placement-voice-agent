# Test-call cheat sheet — Exotel live calls (DTMF / keypad only)

**Read this before anyone is dialled. It corrects the spoken demos from
today's chat.**

## The correction

The simulator and Twilio demos in chat were **spoken**: testers say
"Am I eligible?", "CTC kitni hai?", "Roll 2024001, branch CSE-AI&ML".
That works in the simulator and on Twilio (`<Gather input="speech">`).

**On Exotel — the live path, because Twilio's Buy-a-number page errors —
it does NOT work.** `app/exotel.py` is explicit: ExoML `<Gather>` is
DTMF-only, no speech recognition. If a tester speaks an answer, the
agent hears nothing and the call falls through to the no-input message
and hangs up. **Testers must press keys on the phone keypad, not speak.**

Source of truth: `app/exotel.py` docstring + `_gather()` /
`MENU_DIGITS` / `BRANCH_DIGITS`; `README.md` "Exotel is DTMF, not speech".

## The keypad menu (same for every call)

| Press | Means |
|---|---|
| 1 | English |
| 2 | Hindi |
| 1 | Eligibility — "Am I eligible?" |
| 2 | Date — "When is the drive?" |
| 3 | Venue — "Where is the drive?" |
| 4 | CTC |
| 5 | Rounds |
| 6 | Documents to bring |
| 0 | Callback from the placement office |
| 9 | End the call (goodbye) |

Branch digits: **1 = CSE-AI&ML, 2 = CSE, 3 = IT, 4 = ECE**.

## Who plays whom (mock data only — from `data/students.csv`)

| Tester | Plays | Roll to key in | Branch key | Language key |
|---|---|---|---|---|
| Mohit | Aarav Sharma (S001) | 2 0 2 4 0 0 1 | 1 (CSE-AI&ML) | 1 (English) |
| Tester 2 (name not recorded) | Ananya Singh (S002) | 2 0 2 4 0 0 2 | 1 (CSE-AI&ML) | 2 (Hindi) |
| Tester 3 (not yet verified) | Rohan Gupta (S003) | 2 0 2 4 0 0 3 | 2 (CSE) | 1 (English) |

Nobody uses a real roll number. Real roll numbers match nothing in the
mock database, so the agent would (correctly) refuse to share details.
Real phone numbers stay in Exotel only — never in `students.csv`,
`drives.csv`, or GitHub.

## Outbound call — what actually happens

**If `data/test_mapping.json` exists** (real phone -> S001/S002/S003,
local-only, git-ignored — see `data/test_mapping.example.json`):
the agent already knows the caller, greets them by name, and goes
straight to the menu. The tester only presses menu keys (1–6, 0, 9).
No language / roll / branch keys needed.

**If it does not exist yet** (it does not — checked 2 Dec, ~15:35 IST):
the greeting falls back to the generic path, and the tester must key
language, then the 7-digit roll, then the branch digit, then the menu.
So: create the mapping file before dialling, or the "personalised
greeting" moment in the demo video will not happen.

## Inbound call — what actually happens

Tester calls the trial ExoPhone. Unknown caller, so the agent asks:

1. Press **1** for English / **2** for Hindi.
2. Key the **7-digit mock roll** (e.g. 2024002 for Ananya), then stop —
   the prompt says "then press hash", but the gather submits after
   7 digits, so do not press anything extra.
3. Press the **branch digit** (1 for CSE-AI&ML, 2 for CSE).
4. Agent says "Thank you [name]. You are verified." Then the menu:
   press 1–6 for a question, 0 for callback, 9 to end.

If the roll + branch do not match, the agent asks for the roll again
and shares nothing personal. That is the verification working.

## Known gap — the "Will you be attending?" / decline case

The outbound greeting asks "Will you be attending?" — but the Exotel
menu has **no key for yes or no**. Pressing 1 asks about eligibility,
not "yes". The decline handling Khushi caught and fixed today
("I won't attend" -> logged `declined`, never re-dialled; tests 25 -> 28
pass) only works on **spoken** input, i.e. simulator / Twilio. It
cannot be demonstrated on a live Exotel call as the code stands.

Do not try to demo the decline live on Exotel — it will look like the
agent ignored the tester. Options for Khushi / the builder to choose:
(a) leave the decline out of the live calls and show it in the
simulator segment of the video + report, labelled simulator-only; or
(b) add two menu digits (e.g. 7 = attending, 8 = not attending) before
the test calls, re-test, and then demo it live. That is a code change —
not done here.

## Consent + recording (unchanged from chat)

- Each tester says on the call / on camera: "I consent to this test
  call being recorded." Exotel outbound uses `Record=true`; the
  recording URL arrives in `POST /exotel/status` and is stored on the
  call record. Transcripts + call log are saved for every call anyway.
- Inbound callers from unverified numbers are asked for the account
  PIN first — only verified co-workers skip it.

## Pre-dial checklist (state checked 2 Dec, ~15:35 IST)

- [ ] `data/test_mapping.json` created from the example (does not exist yet)
- [ ] Exotel API creds + ExoPhone + App ID in `.env` (no `.env` exists yet)
- [ ] ngrok running + `PUBLIC_BASE_URL` set (server is running locally
      on port 8000; no ngrok process was running at check time)
- [ ] Exotel flow 'mietstudent1 Landing Flow' Passthru URL set to
      `https://<ngrok-url>/exotel/inbound`
- [ ] 2 verified friends + Khushi verified; 3rd friend still pending —
      start with 2, do not wait for the 3rd
- [ ] Friends' phones on, nearby, on speaker; each knows their mock
      name / roll / language key from the table above
- [ ] Demo script + report are still Twilio-worded (demo script header:
      "record only after the real Twilio test calls"; report trial
      limits quote Twilio's 75 min / 30 days, and its Exotel line says
      "₹1000 credits" while the dashboard Khushi screenshotted shows
      500 credits) — update both to Exotel/DTMF before recording, or
      the video will promise spoken calls the live system cannot do.
