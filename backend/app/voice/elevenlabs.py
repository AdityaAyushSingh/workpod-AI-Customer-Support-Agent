"""ElevenLabs TTS adapter (real server-side speech synthesis).

Streams MP3 audio from ElevenLabs when `ELEVENLABS_API_KEY` is set. STT stays in the browser
(Web Speech); this provider upgrades the *reply* audio to high-quality TTS.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx

from app.config import Settings, get_settings
from app.voice.base import VoiceNotSupported

_API = "https://api.elevenlabs.io/v1/text-to-speech"


class ElevenLabsProvider:
    name = "elevenlabs"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def available(self) -> bool:
        return bool(self.settings.elevenlabs_api_key)

    def capabilities(self) -> dict:
        return {
            "stt": "browser",
            "tts": "server" if self.available() else "browser",
            "session": "none",
            "audio_format": "audio/mpeg",
            "note": "ElevenLabs server TTS." if self.available()
                    else "ELEVENLABS_API_KEY missing — UI falls back to browser TTS.",
        }

    async def tts(self, text: str) -> AsyncIterator[bytes]:
        if not self.available():
            raise VoiceNotSupported("ELEVENLABS_API_KEY is not configured.")
        url = f"{_API}/{self.settings.elevenlabs_voice_id}/stream"
        headers = {"xi-api-key": self.settings.elevenlabs_api_key,
                   "accept": "audio/mpeg", "content-type": "application/json"}
        payload = {"text": text, "model_id": "eleven_turbo_v2",
                   "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}
        async with httpx.AsyncClient(timeout=30.0) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as resp:
                resp.raise_for_status()
                async for chunk in resp.aiter_bytes():
                    if chunk:
                        yield chunk

    async def mint_session(self) -> dict:
        return {}
