"""Voice factory — selects the provider by `VOICE_PROVIDER`, falling back to Web Speech.

If the configured provider is missing its key/config, we return Web Speech so the voice
demo always works without any external setup.
"""

from __future__ import annotations

from app.config import get_settings
from app.voice.base import VoiceProvider
from app.voice.elevenlabs import ElevenLabsProvider
from app.voice.livekit import LiveKitProvider
from app.voice.openai_realtime import OpenAIRealtimeProvider
from app.voice.web_speech import WebSpeechProvider

_PROVIDERS = {
    "web_speech": WebSpeechProvider,
    "elevenlabs": ElevenLabsProvider,
    "openai_realtime": OpenAIRealtimeProvider,
    "livekit": LiveKitProvider,
}


def get_voice() -> VoiceProvider:
    settings = get_settings()
    cls = _PROVIDERS.get(settings.voice_provider, WebSpeechProvider)
    provider = cls(settings)
    if not provider.available():
        return WebSpeechProvider(settings)
    return provider
