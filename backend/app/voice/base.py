"""Voice provider interface.

One interface, four implementations (Web Speech default + ElevenLabs / OpenAI Realtime /
LiveKit). The active provider is chosen by `VOICE_PROVIDER`; if its key is missing the
factory falls back to Web Speech so the demo always has working voice.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol, runtime_checkable


@runtime_checkable
class VoiceProvider(Protocol):
    name: str

    def available(self) -> bool:
        """Whether this provider has the keys/config it needs."""
        ...

    def capabilities(self) -> dict:
        """What the UI should do (browser vs server STT/TTS, session kind)."""
        ...

    async def tts(self, text: str) -> AsyncIterator[bytes]:
        """Synthesize speech audio for `text` (server-side providers only)."""
        ...

    async def mint_session(self) -> dict:
        """Mint an ephemeral session token/url for full-duplex providers."""
        ...


class VoiceNotSupported(Exception):
    """Raised when an operation isn't supported by the active provider."""
