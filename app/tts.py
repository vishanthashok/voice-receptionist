"""Text-to-speech with a 3-way fallback: ElevenLabs -> NVIDIA NIM (Riva-based voice models, the
audio-model family alongside NVIDIA's Nemotron LLMs) -> nothing.

Each provider is optional (only tried if its API key is set) and each call is wrapped so a runtime
failure (bad key, model down, network) just falls through to the next provider. If this module
returns None, main.py falls back further to Twilio's built-in <Say> (Amazon Polly) — the one
fallback that always works with zero extra signups.
"""
from __future__ import annotations

import io
import uuid
import wave

import requests

from app.config import (
    ELEVENLABS_API_KEY,
    ELEVENLABS_VOICE_ID,
    NVIDIA_API_KEY,
    NVIDIA_TTS_FUNCTION_ID,
    NVIDIA_TTS_SAMPLE_RATE,
    NVIDIA_TTS_VOICE,
)

_audio_cache: dict[str, tuple[bytes, str]] = {}


def _elevenlabs_synthesize(text: str) -> tuple[bytes, str] | None:
    if not ELEVENLABS_API_KEY:
        return None
    try:
        resp = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}",
            headers={"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json"},
            json={
                "text": text,
                "model_id": "eleven_turbo_v2_5",
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.content, "audio/mpeg"
    except requests.RequestException:
        return None


def _pcm_to_wav(pcm_bytes: bytes, sample_rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit linear PCM, what Riva TTS returns
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _nvidia_synthesize(text: str) -> tuple[bytes, str] | None:
    """NVIDIA NIM / Riva TTS. Requires `pip install nvidia-riva-client` (not a hard dependency of
    this repo — only needed if you're using this fallback) and a function ID for your chosen voice
    model from https://build.nvidia.com (catalog-specific, verify there if this stops working)."""
    if not (NVIDIA_API_KEY and NVIDIA_TTS_FUNCTION_ID):
        return None
    try:
        import riva.client

        auth = riva.client.Auth(
            uri="grpc.nvcf.nvidia.com:443",
            use_ssl=True,
            metadata_args=[
                ["function-id", NVIDIA_TTS_FUNCTION_ID],
                ["authorization", f"Bearer {NVIDIA_API_KEY}"],
            ],
        )
        service = riva.client.SpeechSynthesisService(auth)
        resp = service.synthesize(
            text,
            voice_name=NVIDIA_TTS_VOICE,
            language_code="en-US",
            sample_rate_hz=NVIDIA_TTS_SAMPLE_RATE,
        )
        return _pcm_to_wav(resp.audio, NVIDIA_TTS_SAMPLE_RATE), "audio/wav"
    except Exception:
        return None


def synthesize(text: str) -> tuple[bytes, str] | None:
    """Returns (audio_bytes, content_type), or None if no provider is configured/working —
    caller should fall back to Twilio's built-in <Say> in that case."""
    return _elevenlabs_synthesize(text) or _nvidia_synthesize(text)


def cache_audio(audio_bytes: bytes, content_type: str) -> str:
    clip_id = uuid.uuid4().hex
    _audio_cache[clip_id] = (audio_bytes, content_type)
    return clip_id


def pop_audio(clip_id: str) -> tuple[bytes, str] | None:
    return _audio_cache.pop(clip_id, None)
