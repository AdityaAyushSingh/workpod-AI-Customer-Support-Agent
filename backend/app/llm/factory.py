"""LLM factory — returns the configured provider (Groq today) as a cached singleton.

`set_llm()` lets tests inject a fake provider so the agent graph can be exercised without a
network call or an API key. Production code only ever calls `get_llm()`.
"""

from __future__ import annotations

from app.llm.base import LLMProvider

_override: LLMProvider | None = None
_cached: LLMProvider | None = None


def set_llm(provider: LLMProvider | None) -> None:
    """Override the provider (used by tests). Pass None to clear."""
    global _override
    _override = provider


def get_llm() -> LLMProvider:
    global _cached
    if _override is not None:
        return _override
    if _cached is None:
        # Imported lazily so importing this module never requires an API key.
        from app.llm.groq_provider import GroqProvider

        _cached = GroqProvider()
    return _cached
