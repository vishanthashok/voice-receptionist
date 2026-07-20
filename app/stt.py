from __future__ import annotations

import asyncio
import json
from typing import Callable, Awaitable

import websockets

from app.config import DEEPGRAM_API_KEY

DEEPGRAM_WS_URL = (
    "wss://api.deepgram.com/v1/listen"
    "?encoding=mulaw&sample_rate=8000&channels=1"
    "&punctuate=true&interim_results=false&endpointing=500"
)


class DeepgramStreamer:
    """Wraps a Deepgram streaming connection for one Twilio call leg."""

    def __init__(self, on_transcript: Callable[[str], Awaitable[None]]):
        self.on_transcript = on_transcript
        self._ws = None
        self._task = None

    async def connect(self):
        if not DEEPGRAM_API_KEY:
            raise RuntimeError("DEEPGRAM_API_KEY not set")
        self._ws = await websockets.connect(
            DEEPGRAM_WS_URL,
            extra_headers={"Authorization": f"Token {DEEPGRAM_API_KEY}"},
        )
        self._task = asyncio.create_task(self._listen())

    async def _listen(self):
        async for message in self._ws:
            data = json.loads(message)
            try:
                transcript = data["channel"]["alternatives"][0]["transcript"]
            except (KeyError, IndexError):
                continue
            if transcript and data.get("is_final"):
                await self.on_transcript(transcript)

    async def send_audio(self, mulaw_bytes: bytes):
        if self._ws is not None:
            await self._ws.send(mulaw_bytes)

    async def close(self):
        if self._ws is not None:
            await self._ws.close()
        if self._task is not None:
            self._task.cancel()
