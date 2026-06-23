"""OpenAI Realtime adapter — mints an ephemeral session token for full-duplex audio.

The browser uses the short-lived token to open a WebRTC session directly with OpenAI; the
secret API key never leaves the server. Requires `OPENAI_API_KEY`.
"""

from __future__ import annotations

import httpx

from app.config import Settings, get_settings
from app.voice.base import VoiceNotSupported

_SESSIONS = "https://api.openai.com/v1/realtime/sessions"


class OpenAIRealtimeProvider:
    name = "openai_realtime"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def available(self) -> bool:
        return bool(self.settings.openai_api_key)

    def capabilities(self) -> dict:
        return {
            "stt": "server" if self.available() else "browser",
            "tts": "server" if self.available() else "browser",
            "session": "openai_realtime" if self.available() else "none",
            "transport": "webrtc",
            "note": "OpenAI Realtime full-duplex." if self.available()
                    else "OPENAI_API_KEY missing — UI falls back to browser Web Speech.",
        }

    async def tts(self, text: str):  # pragma: no cover - realtime uses sessions, not /tts
        raise VoiceNotSupported("Realtime provider uses sessions, not the /tts endpoint.")
        yield b""

    async def mint_session(self) -> dict:
        if not self.available():
            raise VoiceNotSupported("OPENAI_API_KEY is not configured.")
        headers = {"Authorization": f"Bearer {self.settings.openai_api_key}",
                   "Content-Type": "application/json"}
        payload = {"model": self.settings.openai_realtime_model, "voice": "verse"}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(_SESSIONS, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        return {"provider": self.name, "client_secret": data.get("client_secret"),
                "model": self.settings.openai_realtime_model}
