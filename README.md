# AI Voice Receptionist

An AI phone receptionist for small businesses — answers calls 24/7, handles common questions, books appointments, and texts an SMS confirmation. Built entirely on free-tier services so it costs $0 to run a demo.

Sell it as a service: point a business's call-forwarding (or a new number) at this, and they stop losing leads to missed calls.

## Stack (all free tier)

| Piece | Service | Free tier |
|---|---|---|
| Telephony (calls + SMS) | [Twilio](https://www.twilio.com/try-twilio) | Trial account, $15 credit, free number |
| Speech-to-text | Twilio's built-in `<Gather input="speech">` | Free, included |
| Text-to-speech | Twilio's built-in Amazon Polly voices | Free, included |
| LLM | [Groq](https://console.groq.com/keys) | Free API, fast Llama 3.3 70B |
| Booking calendar | [Google Calendar API](https://console.cloud.google.com/) | Free |
| Hosting | [Render](https://render.com) free web service | Free (spins down when idle) |

Optional voice upgrade (not required): set `ELEVENLABS_API_KEY` and/or `NVIDIA_API_KEY` + `NVIDIA_TTS_FUNCTION_ID` for higher-quality TTS. Tried in order — ElevenLabs, then NVIDIA NIM voice models — falling back to Twilio's built-in Polly `<Say>` if neither is set or both fail. See `CONTEXT.md` / `app/tts.py`.

Also optional: Deepgram streaming STT, for a more natural real-time barge-in experience instead of Twilio's turn-based `<Gather>`. See `CONTEXT.md`.

## Quick start (local)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in your keys + business details
uvicorn app.main:app --reload
```

Expose it publicly (Twilio needs to reach it) with a free ngrok tunnel:

```bash
ngrok http 8000
```

Set `PUBLIC_BASE_URL` in `.env` to the ngrok https URL.

## Point Twilio at it

1. Buy/claim your free trial number in the [Twilio console](https://console.twilio.com).
2. Under the number's config, set:
   - **A call comes in** → Webhook → `https://<your-url>/voice` (HTTP POST)
   - **Call status changes** → `https://<your-url>/status` (optional)
3. During Twilio trial, you can only call/text numbers you've verified in the console (Verified Caller IDs). Upgrade the account (still low cost) once you're ready to serve real customers.

## Deploy for free (Render)

1. Push this repo to GitHub (already done if you're reading this from the repo).
2. In Render, "New Web Service" → connect the repo → it will pick up `render.yaml` automatically.
3. Fill in the env vars in the Render dashboard (same as `.env.example`).
4. Once deployed, update `PUBLIC_BASE_URL` and the Twilio webhook to the Render URL.

Free Render web services spin down after inactivity and take ~30s to wake on the next call — acceptable for a demo, mention it if pitching as-is to a client.

## Configuring per business

Everything about the receptionist's persona is env-var driven — no code changes needed per client:

- `BUSINESS_NAME`, `BUSINESS_HOURS`, `BUSINESS_SERVICES`, `BUSINESS_LOCATION`
- `OWNER_CELL_NUMBER` — gets a text if a call sounds urgent
- `SYSTEM_PROMPT` — override entirely if you want full control of the receptionist's voice/personality

## Booking (optional)

Set `GOOGLE_CALENDAR_ID` + `GOOGLE_SERVICE_ACCOUNT_JSON` to have confirmed bookings written straight to the owner's calendar. Without these, bookings still get detected and SMS-confirmed, just not calendar-synced.

To set up: create a Google Cloud service account, enable the Calendar API, share the target calendar with the service account's email (as "Make changes to events"), and paste the service account's JSON key (as one line) into `GOOGLE_SERVICE_ACCOUNT_JSON`.

## For other agents/devs extending this

See `CONTEXT.md`.
