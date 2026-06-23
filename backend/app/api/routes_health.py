"""Liveness + readiness. Reports whether the in-memory store is seeded and whether the
LLM is configured (without leaking the key)."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import get_settings
from app.data.store import get_store

router = APIRouter(tags=["health"])


@router.get("/api/health")
async def health() -> dict:
    settings = get_settings()
    store = get_store()
    stats = await store.stats()
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
        "llm_configured": settings.llm_configured,
        "llm_model": settings.llm_model,
        "voice_provider": settings.voice_provider,
        "store": stats,
    }
