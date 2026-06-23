"""LLM provider abstraction.

The agent depends only on this interface, never on a concrete SDK. `GroqProvider` is the
default implementation, but any provider that satisfies `LLMProvider` (e.g. a different
OpenAI-compatible endpoint) can be swapped in via `llm/factory.py` and the `LLM_*` env vars.

The LLM is used for three *non-authoritative* jobs only: extracting identifiers from a
message, writing a concise thought summary, and drafting the customer reply. It can never
set a decision — that lives in `security/decision_gate`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

# A chat message is a plain dict: {"role": "system|user|assistant|tool", "content": str, ...}
Message = dict[str, Any]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResult:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMProvider(ABC):
    """The contract every provider implements."""

    @property
    @abstractmethod
    def model(self) -> str: ...

    @abstractmethod
    async def chat(
        self, messages: list[Message], *, temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """Single completion, returns the assistant text."""

    @abstractmethod
    def chat_stream(
        self, messages: list[Message], *, temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        """Stream completion tokens as they arrive."""

    @abstractmethod
    async def tool_call(
        self, messages: list[Message], tools: list[dict], *,
        temperature: float | None = None, tool_choice: str | dict = "auto",
    ) -> LLMResult:
        """Completion that may request tool calls (used for identifier extraction)."""
