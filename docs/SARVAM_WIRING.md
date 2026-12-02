# Sarvam wiring for the voicebot — how to call Sarvam, and what to change

Status: verified 2 Dec 2026 with real Sarvam calls through connector
`custom.sarvam`. Evidence and numbers:
`~/workspace/custom-connectors/custom.sarvam/evidence/VERIFICATION.md`.

Rule: the Sarvam API key lives in the runtime as connector `custom.sarvam`
and must never be read, printed, pasted or written into any file, including
`.env`. Every Sarvam call goes through the connector helper below. A request
that skips the helper goes out unauthenticated.

## The helper (only way to reach Sarvam)

```
python3 ~/workspace/custom-connectors/custom.sarvam/bin/sarvam.py <command>
```

The helper fetches a surrogate from authd and places it in the
`api-subscription-key` header. It prints one JSON object on stdout and exits
0 on success, 1 on failure. It never prints a key, a surrogate or a header.

### TTS (text to speech, Bulbul)

```
python3 ~/workspace/custom-connectors/custom.sarvam/bin/sarvam.py tts \
  --text "Namaste, this is the MIET placement drive assistant." \
  --lang en-IN --model bulbul:v4-flash --speaker shubh_enhi_ads \
  --sample-rate 16000 --codec wav --out /tmp/reply.wav
```

Output JSON: `{"ok": true, "ms": 2220, "request_id": "...",
"output": "/tmp/reply.wav", "bytes": 89644, "duration_s": 2.8,
"model": "bulbul:v4-flash", "speaker": "shubh_enhi_ads",
"language_code": "en-IN"}`. The audio file is mono 16-bit WAV at 16 kHz.

Measured 2 Dec 2026: English sentence 2,220 ms, 89,644 bytes, 2.80 s of
audio. Hindi sentence 2,319 ms, 94,764 bytes, 2.96 s of audio. The first
call of a session took 14,988 ms (cold), later calls ~2.2 s. Budget for a
slow first call.

### STT (speech to text, Saaras v4)

```
python3 ~/workspace/custom-connectors/custom.sarvam/bin/sarvam.py stt \
  --file /tmp/caller.wav --lang en-IN --model saaras:v4 --mode transcribe
```

Output JSON: `{"ok": true, "ms": 1706, "request_id": "...",
"transcript": "Namaste, this is the MIT placement drive assistant.",
"language_code": "en-IN", "language_probability": null}`.

Measured 2 Dec 2026 on the TTS audio above: English 1,706 ms, Hindi
2,066 ms. Both transcripts matched the spoken sentence except the acronym
MIET (English heard "MIT", Hindi spelled it out letter by letter). Acronyms
are the weak point.

### Check (proves the key works)

```
python3 ~/workspace/custom-connectors/custom.sarvam/bin/sarvam.py check
```

One minimal TTS call ("Namaste"). Output: `{"ok": true, "check": "tts",
"ms": ..., "audio_bytes": ...}`.

## Expected latency per turn (measured, direct API calls)

- TTS ~2.2 s warm, ~15 s cold first call. STT ~1.7-2.1 s.
- Subprocess spawn adds roughly 0.1 s per call.
- A full turn is therefore about 4-5 s of speech processing alone, before
  dialogue and audio transport. The brief asks for replies within ~3 s.
  On a live call the turn will usually exceed 3 s unless the TTS/STT calls
  overlap with playback or a streaming endpoint is used. Do not state a
  sub-3 s per-turn number in the report until a real call measures it.

## What still has to change in app/speech.py (do not edit yet)

`app/voicebot.py` needs no change. It already calls `sarvam_tts` and
`sarvam_stt` from `app/speech.py`, so rewiring `speech.py` rewires the
voicebot too. The exact edit, keeping the same function signatures and the
same `(result, used_fallback)` contract:

1. Replace the `httpx.post` calls with `subprocess.run` calls to the helper
   above. TTS: run `tts` with `--text`, `--lang`, `--out` to a temp file,
   read the file bytes back, delete the temp file. STT: write the audio
   bytes to a temp `.wav` file, run `stt --file`, parse `transcript` from
   the stdout JSON, delete the temp file.
2. Delete the `config.SARVAM_API_KEY` header usage. Nothing in `speech.py`
   may hold the key. `config.SARVAM_CONFIGURED` should stop reading
   `SARVAM_API_KEY` from the environment and instead mean "the helper
   probe passed". Prove it once at server startup with `sarvam.py check`.
3. Fix the request shapes, which are out of date in the current code:
   - TTS today sends `{"inputs": [text], "target_language_code": ...}`
     with speaker `anushka` and model `bulbul:v3`. Current docs use
     `{"text": ..., "language_code": ...}`. Use model `bulbul:v4-flash`
     and speaker `shubh_enhi_ads` (both verified working 2 Dec 2026).
   - STT today sends model `saarika:v2.5`. That model is deprecated. Use
     `saaras:v4` (verified working 2 Dec 2026).
   - The TTS docstring says "mp3 bytes" but no codec is requested, so the
     API returns WAV. The helper requests WAV explicitly at 16 kHz, which
     is also what the voicebot's ffmpeg conversion and the STT endpoint
     prefer.
4. Raise the timeouts. Today TTS times out at 2.0 s and STT at 5.0 s.
   Measured warm TTS alone is ~2.2 s, so the current TTS timeout would
   fall back on almost every turn. Use 30 s for the subprocess call in
   `speech.py` (the helper itself times out at 60 s for TTS, 120 s for
   STT) and keep the fallback behaviour when the subprocess fails.
5. Keep the fallback contract. `sarvam_tts` and `sarvam_stt` must still
   return `(None, True)` on any failure so the caller falls back or closes
   cleanly. Do not let a helper exception escape into the call loop.

## Failure modes

- No key / connection not set up: the helper exits 1 before sending
  anything (authd reports the missing surrogate, or the request goes out
  with no credential attached). `speech.py` must treat this as fallback
  `(None, True)`. The voicebot already closes the stream cleanly with
  `sarvam_not_configured` in this case.
- 403 `invalid_api_key_error`: the request carried the credential and was
  still rejected. The helper prints the status, the error body and a hint,
  and exits 1. Do not retry the same request unchanged. Check the key in
  the Sarvam dashboard, and only then reconnect with
  `credentials.request_api_access` and `"reconnect": true`.
- 400 (for example a speaker that does not belong to the model): the error
  body lists the valid speakers. Fix `--speaker` / `--model` and retry
  once with the corrected values.
- Timeout: the helper gives up at 60 s (TTS) or 120 s (STT) and exits 1.
  Treat as fallback. Note the ~15 s cold first call observed on 2 Dec.
- Empty transcript: STT returns `"transcript": null` (for example on
  silence or noise). Treat as empty input. The voicebot already
  re-prompts once, then offers a callback and ends the call.
- TTS failure (no `audios` in the response, or a non-zero helper exit):
  treat as fallback. On the Twilio path the caller uses `<Say>`. On the
  voicebot path the stream closes cleanly with `tts_unavailable` logged.
  Never leave a caller in silence.

## Prices (verified from Sarvam docs, 2 Dec 2026)

- Speech to Text: ₹0.49 per minute, pay as you go, billed per second.
- Bulbul v4 Flash TTS: ₹2.00 per 1,000 characters, pay as you go.
- Bulbul v3 TTS: ₹3.00 per 1,000 characters, pay as you go.
- The ₹100 free-credits balance for this account is NOT verified. No usage
  or balance endpoint was found in the docs. Check the balance on the
  Sarvam dashboard, not from this repo.

Worked example from the verified rates: one spoken turn of about 50
characters of reply and about 3 s of caller speech costs about ₹0.10 of
TTS (50 / 1000 x ₹2.00) plus about ₹0.025 of STT (3 / 60 x ₹0.49), about
₹0.13 per turn before telephony. Ten turns is about ₹1.25 of Sarvam cost.
Exotel telephony is separate and not included here.
