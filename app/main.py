from fastapi import FastAPI, Request, Response
from twilio.twiml.voice_response import VoiceResponse, Gather

from app.config import BUSINESS_NAME, PUBLIC_BASE_URL
from app.llm import get_reply, detect_booking_intent
from app.booking import create_booking

app = FastAPI(title="AI Voice Receptionist")

# In-memory conversation store keyed by Twilio CallSid.
# Fine for a single-instance free-tier deploy; swap for Redis if you scale to multiple workers.
_conversations: dict[str, list[dict]] = {}

VOICE = "Polly.Joanna"  # free neural voice included with Twilio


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
    gather.say(
        f"Thanks for calling {BUSINESS_NAME}. How can I help you today?",
        voice=VOICE,
    )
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
        vr.say(reply, voice=VOICE)
        vr.say("You're all set. Thanks for calling, and have a great day!", voice=VOICE)
        vr.hangup()
        _conversations.pop(call_sid, None)
        return Response(content=str(vr), media_type="application/xml")

    gather = Gather(
        input="speech",
        action="/respond",
        speech_timeout="auto",
        method="POST",
    )
    gather.say(reply, voice=VOICE)
    vr.append(gather)
    vr.say("Sorry, I didn't catch that. Give me a call back if you still need help. Goodbye!", voice=VOICE)
    vr.hangup()
    return Response(content=str(vr), media_type="application/xml")


@app.post("/status")
async def status(request: Request):
    """Optional: Twilio call status callback, useful for cleanup/logging."""
    form = await request.form()
    call_sid = form.get("CallSid")
    call_status = form.get("CallStatus")
    if call_status in ("completed", "failed", "busy", "no-answer", "canceled"):
        _conversations.pop(call_sid, None)
    return {"ok": True}
