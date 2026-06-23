"""Auth DTOs."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=200)


class LoginResponse(BaseModel):
    ok: bool
    email: str
    expires_in_minutes: int


class CsrfResponse(BaseModel):
    csrf_token: str
