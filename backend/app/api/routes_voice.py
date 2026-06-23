"""Voice routes — config (which provider/capabilities), server TTS, and session minting.

The default Web Speech provider needs none of these for the browser to do STT/TTS; the
config endpoint just tells the UI that. TTS/session are used by the keyed providers.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from app.schemas.voice import TtsRequest, VoiceConfig, VoiceSessionResponse
from app.voice.base import VoiceNotSupported
from app.voice.factory import get_voice

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.get("/config", response_model=VoiceConfig)
async def voice_config() -> VoiceConfig:
    provider = get_voice()
    return VoiceConfig(provider=provider.name, capabilities=provider.capabilities())


@router.post("/tts")
async def voice_tts(body: TtsRequest):
    provider = get_voice()
    # The generator only raises once iterated, so gate on capabilities up front.
    if provider.capabilities().get("tts") != "server":
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "This provider handles TTS in the browser (no server audio).")
    try:
        return StreamingResponse(provider.tts(body.text), media_type="audio/mpeg")
    except VoiceNotSupported as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/session", response_model=VoiceSessionResponse)
async def voice_session() -> VoiceSessionResponse:
    provider = get_voice()
    try:
        session = await provider.mint_session()
    except VoiceNotSupported as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return VoiceSessionResponse(provider=provider.name, session=session)
