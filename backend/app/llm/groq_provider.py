"""Groq provider via the OpenAI-compatible SDK.

Points the OpenAI Async client at Groq's `/openai/v1` base URL. Adds a bounded
timeout and a small manual retry (we disable the SDK's own retries so behaviour is explicit
and observable). `GROQ_API_KEY` is required — there is no mock fallback by design.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

import structlog
from openai import AsyncOpenAI

from app.config import Settings, get_settings
from app.llm.base import LLMProvider, LLMResult, Message, ToolCall

log = structlog.get_logger("llm")


class GroqProvider(LLMProvider):
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.groq_api_key:
            raise RuntimeError(
                "GROQ_API_KEY is required to run the agent (no mock fallback). "
                "Set it in backend/.env."
            )
        self._client = AsyncOpenAI(
            base_url=self.settings.llm_base_url,
            api_key=self.settings.groq_api_key,
            timeout=self.settings.llm_timeout_seconds,
            max_retries=0,  # we handle retries ourselves
        )
        self._model = self.settings.llm_model

    @property
    def model(self) -> str:
        return self._model

    async def _with_retry(self, factory):
        attempts = self.settings.llm_max_retries + 1
        last_exc: Exception | None = None
        for i in range(attempts):
            try:
                return await factory()
            except Exception as exc:  # noqa: BLE001 - surfaced to caller after retries
                last_exc = exc
                log.warning("llm_call_failed", attempt=i + 1, of=attempts, error=str(exc))
                if i + 1 < attempts:
                    await asyncio.sleep(0.4 * (i + 1))
        assert last_exc is not None
        raise last_exc

    async def chat(
        self, messages: list[Message], *, temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        async def call() -> str:
            resp = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,  # type: ignore[arg-type]
                temperature=self.settings.llm_temperature if temperature is None else temperature,
                max_tokens=max_tokens,
            )
            return resp.choices[0].message.content or ""

        return await self._with_retry(call)

    async def chat_stream(
        self, messages: list[Message], *, temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        stream = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,  # type: ignore[arg-type]
            temperature=self.settings.llm_temperature if temperature is None else temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta

    async def tool_call(
        self, messages: list[Message], tools: list[dict], *,
        temperature: float | None = None, tool_choice: str | dict = "auto",
    ) -> LLMResult:
        async def call() -> LLMResult:
            resp = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,  # type: ignore[arg-type]
                tools=tools,  # type: ignore[arg-type]
                tool_choice=tool_choice,  # type: ignore[arg-type]
                temperature=self.settings.llm_temperature if temperature is None else temperature,
            )
            msg = resp.choices[0].message
            calls: list[ToolCall] = []
            for tc in msg.tool_calls or []:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except (json.JSONDecodeError, TypeError):
                    args = {}
                calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args))
            return LLMResult(content=msg.content or "", tool_calls=calls)

        return await self._with_retry(call)
