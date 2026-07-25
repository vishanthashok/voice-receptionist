import os
from dotenv import load_dotenv

load_dotenv()

# Twilio
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER", "")

# STT
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY", "")

# LLM
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# TTS (optional — falls back to Twilio <Say> if unset)
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")  # "Rachel" default

# NVIDIA NIM voice models (Riva-based TTS, e.g. Magpie/FastPitch — the voice-model family alongside
# NVIDIA's Nemotron LLMs) — free-tier via https://build.nvidia.com. Optional second fallback, tried
# after ElevenLabs and before Twilio's built-in <Say>. Function ID + voice name are catalog-specific;
# grab current values for your chosen model from the NIM's API page on build.nvidia.com.
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
NVIDIA_TTS_FUNCTION_ID = os.getenv("NVIDIA_TTS_FUNCTION_ID", "")
NVIDIA_TTS_VOICE = os.getenv("NVIDIA_TTS_VOICE", "Magpie-Multilingual.EN-US.Sofia")
NVIDIA_TTS_SAMPLE_RATE = int(os.getenv("NVIDIA_TTS_SAMPLE_RATE", "22050"))

# Google Calendar (optional — booking disabled if unset)
GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "")
GOOGLE_SERVICE_ACCOUNT_JSON = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "")

# Public URL of this server (used to build Twilio webhook/stream URLs)
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")

# Shared secret required on the /book webhook (e.g. set as a header in an ElevenLabs Agent tool).
# Leave unset only for local testing — /book creates real calendar events + sends real SMS.
BOOKING_API_KEY = os.getenv("BOOKING_API_KEY", "")

# Business persona — fully configurable per client
BUSINESS_NAME = os.getenv("BUSINESS_NAME", "Your Business")
BUSINESS_HOURS = os.getenv("BUSINESS_HOURS", "Mon-Fri 8am-6pm")
BUSINESS_SERVICES = os.getenv("BUSINESS_SERVICES", "General services")
BUSINESS_LOCATION = os.getenv("BUSINESS_LOCATION", "San Antonio, TX")
OWNER_CELL_NUMBER = os.getenv("OWNER_CELL_NUMBER", "")  # for urgent-call SMS escalation

SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    (
        f"You are the friendly, professional phone receptionist for {BUSINESS_NAME}, "
        f"a business located in {BUSINESS_LOCATION}. "
        f"Business hours: {BUSINESS_HOURS}. Services offered: {BUSINESS_SERVICES}. "
        "Answer caller questions briefly and naturally, like a real receptionist on the phone "
        "(short sentences, no markdown, no lists — this is spoken audio). "
        "If the caller wants to book an appointment, collect their name, phone number, "
        "reason for the visit, and a preferred date/time, then confirm you're booking it. "
        "If the issue sounds urgent (no heat/AC, water leak, no power, medical, etc.), "
        "tell the caller you're notifying the owner right away in addition to booking. "
        "Keep every response under 3 sentences."
    ),
)
