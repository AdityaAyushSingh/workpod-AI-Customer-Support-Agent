"""Voice DTOs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class VoiceConfig(BaseModel):
    provider: str
    capabilities: dict[str, Any] = Field(default_factory=dict)


class TtsRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class VoiceSessionResponse(BaseModel):
    provider: str
    session: dict[str, Any] = Field(default_factory=dict)
