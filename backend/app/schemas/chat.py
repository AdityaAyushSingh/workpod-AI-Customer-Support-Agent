"""Chat DTOs. The request is strictly validated (length-capped) before it reaches the agent."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    # Optional client-supplied hints (still re-validated server-side; never trusted for auth).
    email: str | None = Field(default=None, max_length=320)
    order_id: str | None = Field(default=None, max_length=64)
    zip: str | None = Field(default=None, max_length=16)


SSEEventType = Literal[
    "status", "thought", "tool", "risk", "policy", "decision", "review", "message",
    "error", "done",
]


class SSEEvent(BaseModel):
    type: SSEEventType
    data: dict[str, Any] = Field(default_factory=dict)
