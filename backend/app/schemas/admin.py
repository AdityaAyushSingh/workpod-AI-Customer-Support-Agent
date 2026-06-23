"""Admin DTOs (human-review resolution)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ReviewResolveRequest(BaseModel):
    decision: Literal["APPROVE", "DENY"]
    notes: str = Field(default="", max_length=1000)
