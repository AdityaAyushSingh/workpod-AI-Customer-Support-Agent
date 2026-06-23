"""LiveKit adapter — mints a room access token (JWT) for agent-in-room audio.

Builds a standard LiveKit access token (HS256, signed with the API secret) carrying a
room-join video grant. No extra SDK needed — PyJWT signs the documented claim set. Requires
`LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET`.
"""

from __future__ import annotations

import time
import uuid

import jwt

from app.config import Settings, get_settings
from app.voice.base import VoiceNotSupported


class LiveKitProvider:
    name = "livekit"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def available(self) -> bool:
        return bool(self.settings.livekit_url and self.settings.livekit_api_key
                    and self.settings.livekit_api_secret)

    def capabilities(self) -> dict:
        return {
            "stt": "server" if self.available() else "browser",
            "tts": "server" if self.available() else "browser",
            "session": "livekit" if self.available() else "none",
            "transport": "webrtc",
            "note": "LiveKit room access." if self.available()
                    else "LiveKit keys missing — UI falls back to browser Web Speech.",
        }

    async def tts(self, text: str):  # pragma: no cover - room audio, not /tts
        raise VoiceNotSupported("LiveKit provider uses room sessions, not the /tts endpoint.")
        yield b""

    async def mint_session(self) -> dict:
        if not self.available():
            raise VoiceNotSupported("LiveKit keys are not configured.")
        identity = f"customer-{uuid.uuid4().hex[:8]}"
        room = f"refund-{uuid.uuid4().hex[:8]}"
        now = int(time.time())
        claims = {
            "iss": self.settings.livekit_api_key,
            "sub": identity,
            "nbf": now,
            "exp": now + 3600,
            "video": {"room": room, "roomJoin": True, "canPublish": True,
                      "canSubscribe": True},
        }
        token = jwt.encode(claims, self.settings.livekit_api_secret, algorithm="HS256")
        return {"provider": self.name, "url": self.settings.livekit_url,
                "token": token, "room": room, "identity": identity}
