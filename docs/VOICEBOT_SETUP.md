# Exotel Voicebot (spoken) — setup guide

The SPOKEN path: a real two-way voice conversation over Exotel
AgentStream. The caller **speaks**; our Python backend transcribes
with Sarvam STT, answers with the same rule-based dialogue engine as
every other path, and speaks the reply back with Sarvam Bulbul TTS.
Exotel is only the audio pipe — our code is the core.

Do NOT use Exotel's hosted Voice Agents product
(voicebot.in.exotel.com) for this. It is an all-in-one agent builder,
the same category as Vapi / Retell / Bland, and the challenge bans
all-in-one platforms as the core. The Voicebot **Applet** in the call
flow is different: it only streams audio to *our* server.

Status: built and tested offline + against a local WebSocket server.
**No real phone call has been made on this path yet.** Everything
under "Not yet proven" at the bottom must be measured on a real call
before the report claims it.

## What you need first

- Sarvam API key (₹100 free credits on signup). Without it there is
  NO spoken reply: the stream closes cleanly and the call falls back
  to the DTMF flow. Get the key from the Sarvam dashboard and put it
  in `.env` as `SARVAM_API_KEY` (never in chat, never in code).
- `ffmpeg` installed (converts Sarvam's MP3 reply to the raw PCM
  Exotel needs). Check: `which ffmpeg` — it is already installed on
  this machine (`/usr/bin/ffmpeg`, version 8.1.2).
- Python package `websockets==17.4` — already installed in the project
  venv, but **not yet added to requirements.txt** (another agent owns
  that file). If you rebuild the venv elsewhere, run:
  `pip install websockets==17.4`
- ngrok (free tier). Install from https://ngrok.com/download and
  connect it once with your authtoken (`ngrok config add-authtoken
  <your-token>`).

## New environment variables (add to `.env`)

| Variable | What it is | Required? |
|---|---|---|
| `SARVAM_API_KEY` | Sarvam key (same key the main app uses) | Yes — no key, no speech |
| `VOICEBOT_TOKEN` | Shared token for the WebSocket URL, e.g. `voicebot-test-2026` (pick your own, never commit it) | Strongly recommended before exposing via ngrok |
| `VOICEBOT_PORT` | Port for the voicebot server | No — default `8001` |

## Step 1 — start ngrok for the voicebot port

In a terminal:

```bash
ngrok http 8001
```

Copy the `https://...ngrok-free.app` URL it shows. That is your
public base URL for this path. Keep this terminal open — closing it
kills the tunnel. (The main app uses port 8000 and its own tunnel;
test one path at a time if your ngrok plan refuses a second tunnel.)

## Step 2 — start the voicebot server

In a second terminal, from `~/workspace/placement-voice-agent/`:

```bash
.venv/bin/python -m uvicorn app.voicebot:app --host 0.0.0.0 --port 8001
```

Check it is up:

```bash
curl http://127.0.0.1:8001/health
```

Good response:

```json
{"status":"ok","service":"exotel-voicebot","sarvam_configured":true,"active_calls":0}
```

`sarvam_configured` must be `true` before a real call, or the stream
will close immediately (by design — see "If it fails" below).

## Step 3 — verify the WebSocket locally (before Exotel)

Install the test client package once: `pip install websockets==17.4`
(it is already in the project venv). Then run this from the repo root:

```python
# /tmp/vb_smoke.py — run with: .venv/bin/python /tmp/vb_smoke.py
import asyncio, base64, json, struct, math
import websockets

async def main():
    async with websockets.connect("ws://127.0.0.1:8001/stream") as ws:
        await ws.send(json.dumps({"event": "connected"}))
        await ws.send(json.dumps({"event": "start", "CallSid": "smoke-1",
                                  "CallFrom": "+919999999999",
                                  "streamSid": "smoke-1"}))
        msg = json.loads(await ws.recv())
        print("greeting:", msg["event"],
              len(base64.b64decode(msg["media"]["payload"])), "bytes")
        await ws.send(json.dumps({"event": "stop"}))

asyncio.run(main())
```

Good output: one line like
`greeting: media 6400 bytes` (the exact byte count varies with the
reply; what matters is `event: media` and a payload of 3200+ bytes).
If the socket closes at once with no media, Sarvam is not configured
— re-check Step 2 and your `.env`.

## Step 4 — wire the Exotel flow

1. In my.exotel.com, open MANAGE → App Bazaar → Custom Apps →
   **mietstudent1 Landing Flow** (App ID 1407732) → Edit.
2. Drag the **Voicebot** applet onto **Call Start** (it is in the
   Voice Applets palette — confirmed visible on this account,
   2 Dec 2026).
3. Set its **URL** to (replace `<ngrok-url>` and `<token>`):

   ```
   wss://<ngrok-url>/stream?sample-rate=8000&token=<VOICEBOT_TOKEN>
   ```

   If you did not set `VOICEBOT_TOKEN`, leave `&token=...` off.
4. Turn **Record** ON in the Voicebot applet.
5. Drag a **Passthru** applet immediately AFTER the Voicebot applet
   and set its URL to:

   ```
   https://<ngrok-url>/voicebot/passthru
   ```

   (Same ngrok tunnel — the voicebot server on port 8001 serves both.
   This endpoint exists in `app/voicebot.py`; it stores the recording
   URL on the call record. Do NOT point Passthru at
   `/exotel/passthru` — no such endpoint exists in this repo.)
6. Click **SAVE**.

## Step 5 — make a test call

Outbound (Exotel dials the tester, flow runs the Voicebot applet).
Replace the placeholders only — never paste real keys into a shared
doc or chat:

```bash
curl -u "<EXOTEL_API_KEY>:<EXOTEL_API_TOKEN>" \
  -X POST "https://api.in.exotel.com/v1/Accounts/<EXOTEL_SID>/Calls/connect" \
  -d "From=<tester phone, e.g. +91...>" \
  -d "CallerId=<your ExoPhone>" \
  -d "Url=https://my.exotel.com/<EXOTEL_SID>/exoml/start_voice/1407732" \
  -d "CallType=trans" \
  -d "Record=true" \
  -d "TimeLimit=600"
```

Inbound: the tester dials the ExoPhone; the flow runs the Voicebot
applet and the agent greets them. (Unverified inbound callers are
asked for the account PIN by Exotel first — verified co-workers skip
it.)

Test order: one outbound call first (Mohit as Aarav, roll 2024001),
then inbound, then the 3-at-once demo once the third friend is
verified.

### Caller identification (personalised greeting)

Copy the example to the real mapping file (local only, git-ignored,
never committed):

```bash
cp data/test_mapping.example.json data/test_mapping.json
# then edit data/test_mapping.json: {"+91<friend's real phone>": "S001", ...}
```

Phones match on their last 10 digits. If the file is absent, the
agent greets generically and asks for roll + branch **by speech**
("roll 2024001, branch CSE AI ML"). DTMF digits also work as a
backup during a spoken call (7 digits = roll, then 1–4 = branch,
then the usual menu).

## Step 6 — check the call log

The voicebot writes to the SAME SQLite database as the main app
(`data/placement.db` by default), so the traceability log is shared.
With the main app running (port 8000):

```bash
curl http://127.0.0.1:8000/calls/<call_id>
```

Each turn carries `stt_ms`, `dialogue_ms`, `tts_ms` and `total_ms` —
use those numbers for the report's measured latency, never estimates.
The recording URL (when Record is on) lands in `recording_url` via
the Passthru applet.

## If it fails

| Symptom | Likely cause | Fix / fallback |
|---|---|---|
| Call ends immediately, no greeting | ngrok tunnel down, or wrong wss URL, or server not running | Restart ngrok + the server (Steps 1–2), re-check the URL in the flow, SAVE the flow |
| Socket closes at once, call logged `failed` / `sarvam_not_configured` | No Sarvam key | Add `SARVAM_API_KEY` to `.env`, restart the server |
| Greeting plays, then silence mid-call | Sarvam STT/TTS timed out or ffmpeg missing | Check `which ffmpeg`; check the server log; the call is logged `failed` / `tts_unavailable` |
| Caller speaks but agent never answers | VAD threshold / STT returned empty twice | The agent re-prompts once, then offers a callback and ends gracefully — check the transcript in the call log |
| Voicebot applet errors in Exotel | Exotel could not reach the wss endpoint (bad TLS, wrong host, token mismatch) | Check the token in the URL matches `VOICEBOT_TOKEN`; use the ngrok `https` URL with `wss://`; fall back to the DTMF flow (see below) |

**Fallback:** the DTMF Exotel flow (`app/exotel.py`) is untouched by
this build. If the Voicebot path fails on a real call, use the DTMF
flow for the demo and label the spoken conversation as simulator-only
in the video/report — do not present a keypad call as a spoken one.

## How the pieces fit (for the report / interview)

- `app/voicebot.py` — standalone FastAPI app (port 8001), WebSocket
  `/stream`, `GET /health`, `POST /voicebot/passthru`.
- Audio in/out: base64 raw/slin 16-bit 8 kHz mono PCM, chunks that are
  multiples of 320 bytes, 3.2 KB–100 KB each (final chunk zero-padded
  to 3.2 KB).
- Utterance detection: energy VAD, ~700 ms of silence ends an
  utterance, <300 ms of speech is treated as noise; max 15 s per
  utterance. One Sarvam STT HTTP call per utterance (no streaming STT
  in the free tier as far as we could verify).
- Barge-in: media arriving while a reply streams stops the reply and
  the new utterance is processed.
- Silence: no audio for ~8 s after a reply → one re-prompt → goodbye.
  Empty STT twice → callback offer → goodbye. A call never ends in
  silence without a spoken goodbye.
- Decline: spoken "I won't attend" hits the existing decline intent
  in `app/dialogue.py` and is logged as outcome `declined`, never
  retried (verified by test).
- Concurrency: one asyncio task per connection, no shared mutable
  state between calls except the SQLite writer (WAL on). Same
  bottleneck as the main app: SQLite serialises writers, so the
  1,000-simultaneous-call plan needs Postgres or an async log queue
  (see `docs/ARCHITECTURE.md`).
- Where Gemini would plug in later: in `VoicebotCall._process_text`,
  after the rule-based engine returns `out_of_scope` — call Gemini
  with a 2.5 s timeout and fall back to the rule-based reply on any
  error/timeout, exactly like the Twilio path does. Not in v1, so
  answers stay deterministic and fast.

## Not yet proven (measure before claiming)

- No real phone call has been made on this path. Real per-turn
  latency is unknown: fake-client tests measure dialogue at ~0.1 ms
  and STT/TTS at 3–5 ms, but real Sarvam STT/TTS over the network is
  expected to be ~1–3 s per turn and must be measured from the call
  log before the report states a number.
- Exotel's exact `start`-event JSON field names (`CallSid` /
  `CallFrom`) are handled tolerantly (several spellings accepted) but
  unconfirmed on a live call — check the first real call's log.
- Sarvam has no streaming STT in the free tier as far as we could
  verify; if a streaming endpoint exists, the one-utterance-per-call
  design can be replaced, but do not claim streaming until verified
  in Sarvam's docs.
- 5 simultaneous calls are handled by design (asyncio, one task per
  connection) but have not been load-tested on this path; the HTTP
  load-test numbers in the report are for the rule-based dialogue
  only, not for live audio.
- Costs: Sarvam STT is ₹0.49/min (pay-as-you-go, verified); the
  Bulbul TTS rate was NOT verified — check Sarvam's pricing page
  before the report states a per-call cost.
