"""Default voice provider: the browser's Web Speech API.

No keys, no server audio. `/api/voice/config` reports these capabilities and the frontend
uses `SpeechRecognition` (mic → text) and `speechSynthesis` (reply → speech) directly.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from app.voice.base import VoiceNotSupported


class WebSpeechProvider:
    name = "web_speech"

    def __init__(self, settings=None) -> None:
        self.settings = settings

    def available(self) -> bool:
        return True

    def capabilities(self) -> dict:
        return {
            "stt": "browser",          # SpeechRecognition
            "tts": "browser",          # speechSynthesis
            "session": "none",
            "note": "Uses the browser Web Speech API — no API key required.",
        }

    async def tts(self, text: str) -> AsyncIterator[bytes]:  # pragma: no cover - never called
        raise VoiceNotSupported("Web Speech TTS happens in the browser, not the server.")
        yield b""  # unreachable; keeps this an async generator

    async def mint_session(self) -> dict:
        return {}
