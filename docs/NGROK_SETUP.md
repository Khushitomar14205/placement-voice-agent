# ngrok setup — expose the local server so Exotel / Twilio can reach it

Twilio and Exotel cannot call `http://localhost:8000` — it only exists on
this machine. ngrok (free tier) gives the server a public `https://` URL
and forwards it to port 8000. No payment details, no card.

## 1. Install ngrok (free tier)

Download from https://ngrok.com/download and unzip, or:

```bash
# Linux (64-bit) — check https://ngrok.com/download for the current file
curl -s https://ngrok-agent.s3.amazonaws.com/ngrok.asc | sudo tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null
echo "deb https://ngrok-agent.s3.amazonaws.com buster main" | sudo tee /etc/apt/sources.list.d/ngrok.list
sudo apt update && sudo apt install ngrok
```

Then connect your free account (sign up at https://dashboard.ngrok.com/signup,
no card) and run the authtoken command it shows you:

```bash
ngrok config add-authtoken <your-free-authtoken>
```

## 2. Start the server first, then ngrok

```bash
bash run.sh            # server on http://localhost:8000 (leave it running)
ngrok http 8000        # in a second terminal; leave it running
```

ngrok prints a line like:

```
Forwarding  https://a1b2-c3d4-ef56.ngrok-free.app -> http://localhost:8000
```

That `https://...ngrok-free.app` URL is your `PUBLIC_BASE_URL`. It changes
every time ngrok restarts on the free tier — copy the fresh one each time.

## 3. Point the app at it

```bash
# in .env (never commit .env)
PUBLIC_BASE_URL=https://a1b2-c3d4-ef56.ngrok-free.app
```

Restart the server so it picks the new value up (`bash run.sh` again),
then prove the public URL reaches the local server:

```bash
curl https://a1b2-c3d4-ef56.ngrok-free.app/health
# expect: {"status":"ok","twilio_configured":false,"exotel_configured":false,...}
```

If that curl works from this machine, Exotel and Twilio can reach it too.

## 4. Set the webhooks to that URL

**Exotel** (App Bazaar -> 'mietstudent1 Landing Flow' -> Passthru applet):
set the Passthru URL to `https://<your-ngrok-url>/exotel/inbound`.
The flow's own URL stays the `Url` in outbound API calls (see README).

**Twilio** (Console -> your phone number -> Voice):
- Voice webhook: `https://<your-ngrok-url>/voice/inbound`
- Status callback: `https://<your-ngrok-url>/voice/status`

## 5. Test through the public URL

```bash
# Exotel inbound dry-run through ngrok (no keys needed, no call dialled)
curl -X POST https://<your-ngrok-url>/exotel/inbound \
  -d 'CallSid=TEST123' -d 'CallFrom=+919800000001'
# expect: ExoML XML with a greeting + <Gather numDigits="1" ...>

# Twilio inbound dry-run
curl -X POST https://<your-ngrok-url>/voice/inbound \
  -d 'CallSid=TEST123' -d 'From=+919800000001'
# expect: TwiML XML with a greeting + <Gather input="speech" ...>
```

## Gotchas

- Free ngrok URLs change on every restart. If calls suddenly stop
  reaching the server, the URL changed — copy the new one into `.env`,
  restart, and update the Exotel Passthru URL / Twilio webhook.
- ngrok free shows a warning page on the *first* browser visit; API /
  webhook POSTs from Exotel/Twilio are not affected.
- Keep both terminals (server + ngrok) running during test calls. If
  either stops, inbound calls fail and outbound calls get no answer.
