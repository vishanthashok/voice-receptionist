from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel
from twilio.twiml.voice_response import VoiceResponse, Gather

from app.config import BOOKING_API_KEY, BUSINESS_NAME, PUBLIC_BASE_URL
from app.llm import get_reply, detect_booking_intent
from app.booking import create_booking
from app.tts import synthesize, cache_audio, pop_audio

app = FastAPI(title="AI Voice Receptionist")

# In-memory conversation store keyed by Twilio CallSid.
# Fine for a single-instance free-tier deploy; swap for Redis if you scale to multiple workers.
_conversations: dict[str, list[dict]] = {}

VOICE = "Polly.Joanna"  # free neural voice included with Twilio — final fallback if no TTS provider is set


def _speak(container, text: str) -> None:
    """Speak `text` into a TwiML container (VoiceResponse or Gather). Tries ElevenLabs, then NVIDIA
    NIM voice models (see app/tts.py); falls back to Twilio's built-in <Say> if neither is
    configured or both fail."""
    result = synthesize(text)
    if result is not None:
        audio_bytes, content_type = result
        clip_id = cache_audio(audio_bytes, content_type)
        container.play(f"{PUBLIC_BASE_URL}/tts/{clip_id}")
    else:
        container.say(text, voice=VOICE)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/voice")
async def voice(request: Request):
    """Entry webhook Twilio hits when a call comes in."""
    form = await request.form()
    call_sid = form.get("CallSid")
    _conversations[call_sid] = []

    vr = VoiceResponse()
    gather = Gather(
        input="speech",
        action="/respond",
        speech_timeout="auto",
        method="POST",
    )
    _speak(gather, f"Thanks for calling {BUSINESS_NAME}. How can I help you today?")
    vr.append(gather)
    # If caller says nothing, loop back and ask again.
    vr.redirect("/voice", method="POST")
    return Response(content=str(vr), media_type="application/xml")


@app.post("/respond")
async def respond(request: Request):
    """Called after each turn of caller speech."""
    form = await request.form()
    call_sid = form.get("CallSid")
    speech_result = form.get("SpeechResult", "")

    conversation = _conversations.setdefault(call_sid, [])
    conversation.append({"role": "user", "content": speech_result})

    reply = get_reply(conversation)
    conversation.append({"role": "assistant", "content": reply})

    booking = detect_booking_intent(conversation)

    vr = VoiceResponse()

    if booking:
        create_booking(
            name=booking.get("name", ""),
            phone=booking.get("phone", "") or form.get("From", ""),
            reason=booking.get("reason", ""),
            preferred_time=booking.get("preferred_time", ""),
            urgent=booking.get("urgent", False),
        )
        _speak(vr, reply)
        _speak(vr, "You're all set. Thanks for calling, and have a great day!")
        vr.hangup()
        _conversations.pop(call_sid, None)
        return Response(content=str(vr), media_type="application/xml")

    gather = Gather(
        input="speech",
        action="/respond",
        speech_timeout="auto",
        method="POST",
    )
    _speak(gather, reply)
    vr.append(gather)
    _speak(vr, "Sorry, I didn't catch that. Give me a call back if you still need help. Goodbye!")
    vr.hangup()
    return Response(content=str(vr), media_type="application/xml")


@app.get("/tts/{clip_id}")
def tts_audio(clip_id: str):
    """Serves a generated TTS clip so Twilio's <Play> can fetch it by URL. One-shot: popped from
    the cache on read, since Twilio only ever needs to fetch each clip once."""
    cached = pop_audio(clip_id)
    if cached is None:
        return Response(status_code=404)
    audio_bytes, content_type = cached
    return Response(content=audio_bytes, media_type=content_type)


class BookingRequest(BaseModel):
    name: str
    phone: str
    reason: str
    preferred_time: str
    urgent: bool = False


@app.post("/book")
async def book(payload: BookingRequest, x_api_key: Optional[str] = Header(default=None)):
    """Webhook for an external agent (e.g. an ElevenLabs Conversational AI tool) to create a booking
    once it has collected name/phone/reason/preferred_time from the caller itself."""
    if BOOKING_API_KEY and x_api_key != BOOKING_API_KEY:
        raise HTTPException(status_code=401, detail="unauthorized")

    status = create_booking(
        name=payload.name,
        phone=payload.phone,
        reason=payload.reason,
        preferred_time=payload.preferred_time,
        urgent=payload.urgent,
    )
    return {"status": status}


@app.post("/status")
async def status(request: Request):
    """Optional: Twilio call status callback, useful for cleanup/logging."""
    form = await request.form()
    call_sid = form.get("CallSid")
    call_status = form.get("CallStatus")
    if call_status in ("completed", "failed", "busy", "no-answer", "canceled"):
        _conversations.pop(call_sid, None)
    return {"ok": True}
