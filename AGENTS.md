# AGENTS.md

## Cursor Cloud specific instructions

This repo is a single Python FastAPI service: an AI phone receptionist (Twilio voice webhooks + Groq LLM + optional Google Calendar/Twilio SMS). See `README.md` and `CONTEXT.md` for product/architecture details.

### Running the service

- The update script provisions a virtualenv at `.venv` and installs `requirements.txt`. Activate it first: `source .venv/bin/activate`.
- Dev server (hot reload): `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`. The `render.yaml` start command (`--host 0.0.0.0 --port $PORT`, no `--reload`) is the production variant — use `--reload` for development.
- Config is env-var driven via `app/config.py` (loads `.env` through `python-dotenv`). Copying `.env.example` to `.env` is optional; every var has a working default, so the server boots and all webhooks return valid TwiML with zero secrets set.

### Non-obvious behavior (important for testing)

- The app degrades gracefully when secrets are absent: no `GROQ_API_KEY` → `get_reply` returns a canned "trouble connecting" fallback (no LLM call); no Twilio creds → SMS is skipped; no `GOOGLE_SERVICE_ACCOUNT_JSON`/`GOOGLE_CALENDAR_ID` → calendar write is skipped. So endpoints are fully testable without any external accounts.
- To exercise the real AI conversation and booking SMS/calendar, set `GROQ_API_KEY` (required for LLM) and Twilio creds (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`) as secrets. These are external free-tier accounts, not available by default in this environment.
- Conversation state is an in-memory dict in `app/main.py` keyed by Twilio `CallSid` — it resets on server restart and does not survive `--reload` reloads or multiple workers.
- No lint or automated-test tooling is configured in this repo (no pytest/ruff/flake8 config). Verify changes by hitting the webhooks directly, e.g. `curl -X POST localhost:8000/voice -d "CallSid=x&From=+15125550100"` and `curl -X POST localhost:8000/respond -d "CallSid=x&SpeechResult=hello"`.
- `app/stt.py` is an unused Deepgram streaming stub, intentionally not wired into `main.py`.
