# Run the voice agent on your laptop (Windows) + ngrok

Why: the server on Pippo's machine cannot get a stable public address
(see the tunnel notes in the chat — every free tunnel from that machine
fails or throttles). On your own laptop, ngrok works normally, and
Exotel can reach your server at a public `https://…ngrok-free.app`
address. The voicebot code is the same; only the Sarvam key comes from
a local `.env` file instead of the connector.

## 0. What you need
- A Windows laptop with internet.
- Your Sarvam API key (you already have one — Sarvam dashboard →
  Key Management → copy it). **Never paste it in chat**; it goes only
  into the `.env` file on your laptop.
- Your Exotel account (already set up) and the trial ExoPhone number.
- The repo on GitHub (Pippo pushes it first — say "push it").

## 1. Install the tools
1. **Python 3.12** — python.org → Downloads → Windows installer.
   Tick **"Add python.exe to PATH"** during install. Check in
   PowerShell: `python --version` should print 3.12.x.
2. **Git** — git-scm.com → Download for Windows. Check: `git --version`.
3. **ffmpeg** — in PowerShell: `winget install Gyan.FFmpeg`
   (or download from gyan.dev and add it to PATH). Check: `ffmpeg -version`.
   The voicebot needs ffmpeg to convert Sarvam's MP3 to raw audio.
4. **ngrok** — ngrok.com → sign up free → download the Windows zip →
   unzip it somewhere, e.g. `C:\ngrok\`. Then in PowerShell, from that
   folder: `.\ngrok config add-authtoken <your-ngrok-token>` (the token
   is on your ngrok dashboard). One-time setup.

## 2. Get the code
```powershell
git clone https://github.com/Khushitomar14205/placement-voice-agent.git
cd placement-voice-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
(If PowerShell refuses the Activate script, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.)

## 3. Set the secrets (local only, never committed)
```powershell
copy .env.example .env
notepad .env
```
Fill in exactly these two lines in `.env` (leave the rest as they are):
```
SARVAM_API_KEY=<paste your Sarvam key here>
VOICEBOT_TOKEN=<any random word you pick, e.g. mango-voice-4821>
```
Save and close. `.env` is git-ignored — it never goes to GitHub.

## 4. Start the servers (two PowerShell windows)
Window 1 — the voicebot (spoken calls, port 8001):
```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.voicebot:app --host 0.0.0.0 --port 8001
```
Window 2 — the main app (call log, port 8000):
```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.twilio_app:app --host 0.0.0.0 --port 8000
```
Check the voicebot is healthy: open
`http://localhost:8001/health` in your browser — it must say
`"sarvam_configured": true`. If it says false, the Sarvam key in
`.env` is wrong or missing.

## 5. Open the public tunnel
Window 3 — from the ngrok folder:
```powershell
.\ngrok http 8001
```
Copy the `https://…ngrok-free.app` address it shows. (Free ngrok
changes the address every time you restart it — that is fine, just
use the fresh one.)

## 6. Point Exotel at it
1. Exotel dashboard → App Bazaar → open **mietstudent1 Landing Flow**
   (App ID 1407732).
2. Drag **Voicebot** onto **Call Start**.
3. Paste the WebSocket URL (note `wss://`, and use the ngrok address
   from step 5, no `https://`):
   `wss://<your-ngrok-address>/stream?sample-rate=8000&token=<VOICEBOT_TOKEN>`
   (same token value as in `.env`; leave `&token=…` out only if you
   left VOICEBOT_TOKEN empty).
4. Turn **Record ON**.
5. Add **Passthru** after Voicebot →
   `https://<your-ngrok-address>/voicebot/passthru`.
6. **SAVE** the flow.

## 7. Make the test call (you, as Ananya, in Hindi)
1. From your phone, call the trial ExoPhone number.
2. The agent greets you in Hindi. Say your roll number **2024002**
   and branch **CSE-AI&ML** when it asks.
3. Ask e.g. "Main eligible hoon?" or "Drive kab hai?" — it answers
   from the mock Cognizant drive data.
4. Hang up when done.

## 8. Check the call log
Open `http://localhost:8000/calls` — your call is there with its
transcript, per-turn latencies and outcome. That is the evidence for
the report (5 calls) and the demo video.

## If something fails
- `sarvam_configured: false` → wrong/missing SARVAM_API_KEY in `.env`.
- Exotel says the Voicebot session failed → the wss URL is wrong, the
  token does not match `.env`, or ngrok is not running.
- The call connects but stays silent → check window 1 (voicebot) for
  errors; the agent never leaves a caller in silence on purpose — a
  `sarvam_not_configured` or `tts_unavailable` error is logged there.
- ngrok address changed after a restart → paste the new address into
  the flow (step 6) and SAVE again.

## Notes
- Keep both server windows + ngrok running for the whole test session.
- The free ngrok address works for testing and the demo video; it is
  not a production setup, and the report says so honestly.
- The DTMF (keypad) path on port 8000 (`/exotel/inbound`) is the
  fallback if the spoken path fails — same Exotel flow, IVR Menu
  applet instead of Voicebot. See docs/NGROK_SETUP.md.
