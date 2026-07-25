# CONTEXT.md — for agents/LLMs picking up this repo

Read this before editing. It explains why things are built the way they are, not just what the code does.

## What this is

An AI phone receptionist product for small local businesses (originally scoped for San Antonio HVAC/plumbing/auto/dental). It answers inbound calls, converses naturally, detects booking intent, creates a calendar event, and texts confirmations — all using only free-tier services so it can be demoed/sold at zero infra cost.

## Core design decision: turn-based Gather, not raw media streaming

There are two ways to build a Twilio voice bot:

1. **Turn-based** (what this repo uses): Twilio's `<Gather input="speech">` records the caller, runs its own free speech-to-text, and posts the transcript to your webhook. You reply with `<Say>` (Twilio's built-in Amazon Polly TTS). Simple HTTP request/response, no websockets, no extra API keys beyond Twilio + Groq.
2. **Real-time streaming**: Twilio Media Streams sends raw audio over a WebSocket, you pipe it to a streaming STT (Deepgram), get partial transcripts, generate a reply, stream it through a TTS (ElevenLabs) back over the same socket. Lower latency, supports barge-in, but needs 2 more paid-adjacent free-tier accounts and is much more code/failure surface.

**We chose (1) as the default** because it needs zero extra signups beyond Twilio + Groq and is far more reliable to demo. `app/stt.py` contains a working Deepgram streaming client stub for anyone who wants to build path (2) — it is NOT wired into `main.py`. If you want to add real-time streaming, you'd add a `/media-stream` WebSocket route, use `<Connect><Stream>` in the TwiML instead of `<Gather>`, and add an `app/tts.py` for ElevenLabs (currently doesn't exist — build it analogous to `stt.py`).

## File map

- `app/config.py` — all env vars, including the fully-templated `SYSTEM_PROMPT`. Change business persona via env vars, not code.
- `app/main.py` — the whole call flow. `/voice` starts the call, `/respond` handles each turn. Conversation state lives in an in-memory dict keyed by Twilio `CallSid` (`_conversations`). This resets on server restart and doesn't work across multiple server instances — fine for a single free-tier Render instance, but swap for Redis/a DB before scaling past one worker.
- `app/llm.py` — two Groq calls per turn: `get_reply` (the conversational response) and `detect_booking_intent` (a separate structured-JSON extraction call asking "is there a complete booking here yet"). Kept as two calls instead of one function-calling call because Groq's tool-calling support varies by model; plain JSON mode is more reliable across model swaps.
- `app/booking.py` — creates the Google Calendar event (only if `GOOGLE_SERVICE_ACCOUNT_JSON` + `GOOGLE_CALENDAR_ID` are set) and sends Twilio SMS confirmations to the customer, plus an urgent-alert SMS to `OWNER_CELL_NUMBER` if the LLM flagged the call urgent. The booked time slot is currently a naive "2 hours from now" placeholder (`create_booking`'s `start = datetime.utcnow() + timedelta(hours=2)`) — `preferred_time` from the caller is stored in the event description but not parsed into an actual datetime. Real datetime parsing (e.g. via `dateparser` or another LLM call) is the natural next improvement.
- `app/stt.py` — optional/unused Deepgram streaming client, see design decision above.
- `app/tts.py` — optional TTS upgrade, tried in order: ElevenLabs, then NVIDIA NIM voice models
  (Riva-based, e.g. Magpie/FastPitch — the voice-model family alongside NVIDIA's Nemotron LLMs),
  then `None`. `main.py`'s `_speak()` helper falls back to Twilio's built-in `<Say>` (Polly) if
  `synthesize()` returns `None` — so the call always works even with zero TTS keys set. Generated
  clips are cached in-memory and served once via `GET /tts/{clip_id}` so Twilio's `<Play>` can fetch
  them (same single-instance caveat as `_conversations`). NVIDIA path needs `pip install
  nvidia-riva-client` plus a function ID for your chosen model from build.nvidia.com — catalog-
  specific, verify there if it stops resolving.

## Known limitations / things a future agent should know before "fixing"

- Twilio trial accounts can only call/text **verified** numbers (Verified Caller IDs in the console) until the account is upgraded. This is a Twilio account restriction, not a bug in this code.
- Render's free tier spins the service down after inactivity; the first call after idle will be slow (~30s) while it wakes. Not fixable without a paid tier or a keep-alive ping (careful: keep-alive pings can violate some free-tier ToS — check before adding one).
- `preferred_time` booking is not parsed to a real date — see `app/booking.py` note above.
- No auth/rate-limiting on the webhooks. Fine since Twilio validates via signature in production usage, but this repo does NOT currently validate `X-Twilio-Signature` — add that (`twilio.request_validator.RequestValidator`) before treating this as production-hardened.
- Conversation memory is per-process and in-memory; won't survive restarts or multi-instance deploys.

## Using an external conversational agent (e.g. ElevenLabs Agents) instead of the built-in flow

`POST /book` exists so an external voice agent (ElevenLabs Conversational AI, Vapi, etc.) can be
the one talking to the caller — handling STT/LLM/TTS itself — and just hit this repo to actually
execute a booking once it has collected details. Body: `{"name", "phone", "reason", "preferred_time", "urgent"}`.
Protect it with `BOOKING_API_KEY` (sent as an `X-Api-Key` header) since it sends real SMS and writes
real calendar events. In this mode `/voice` and `/respond` (the Twilio+Groq turn-based flow) aren't
used — the external agent's own telephony integration (e.g. ElevenLabs' Twilio number import) is
the caller-facing side instead.

## Extension points

- **New vertical/business**: just change env vars (`BUSINESS_NAME`, `BUSINESS_SERVICES`, etc.) or set a fully custom `SYSTEM_PROMPT`. No code changes needed.
- **CRM integration** (Jobber/ServiceTitan/Housecall Pro): add a new module alongside `booking.py`, call it from the same spot in `main.py`'s `/respond` where `create_booking` is called.
- **Swap LLM provider**: `app/llm.py` is the only file that talks to Groq — swap the client there, keep the same `get_reply`/`detect_booking_intent` function signatures and `main.py` doesn't need to change.
- **Real datetime parsing for bookings**: replace the placeholder logic in `app/booking.py::create_booking`.
