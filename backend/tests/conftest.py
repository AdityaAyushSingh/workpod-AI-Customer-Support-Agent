"""Shared test fixtures.

Sets test-friendly env BEFORE the app is imported (high rate limit, a dummy GROQ key, a
deterministic secret), resets the in-memory store per test, and injects a FakeLLM so the
agent graph runs without any network call or real API key.
"""

from __future__ import annotations

import json
import os

os.environ["STORE_BACKEND"] = "memory"  # tests use the ephemeral in-memory store
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["GROQ_API_KEY"] = "test-key"
os.environ["ENVIRONMENT"] = "development"
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret-0123456789"
os.environ["ADMIN_EMAIL"] = "admin@refundagent.io"
os.environ["ADMIN_PASSWORD"] = "admin12345"

import pytest  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from fastapi.testclient import TestClient  # noqa: E402

from app.agent.graph import build_graph  # noqa: E402
from app.agent.state import AgentDeps  # noqa: E402
from app.data import seed  # noqa: E402
from app.data.models import Conversation  # noqa: E402
from app.data.store import get_store, reset_store  # noqa: E402
from app.llm.base import LLMProvider, LLMResult  # noqa: E402
from app.llm.factory import set_llm  # noqa: E402
from app.main import app  # noqa: E402
from app.security import auth as auth_mod  # noqa: E402
from app.services.trace import TraceService  # noqa: E402

ADMIN = {"email": "admin@refundagent.io", "password": "admin12345"}


class FakeLLM(LLMProvider):
    """Deterministic stand-in. Returns no tool calls (agent uses regex + client hints),
    a canned reply, and can be told to fail to exercise resilience paths."""

    def __init__(self, reply: str = "Here is your reply.", fail: bool = False) -> None:
        self.reply = reply
        self.fail = fail

    @property
    def model(self) -> str:
        return "fake"

    async def chat(self, messages, **kw) -> str:
        if self.fail:
            raise RuntimeError("llm unavailable")
        return self.reply

    async def chat_stream(self, messages, **kw):
        if self.fail:
            raise RuntimeError("llm unavailable")
        yield self.reply

    async def tool_call(self, messages, tools, **kw) -> LLMResult:
        if self.fail:
            raise RuntimeError("llm unavailable")
        return LLMResult(content="", tool_calls=[])


class ScriptedLLM(FakeLLM):
    """FakeLLM that returns a fixed identifier extraction (e.g. a name)."""

    def __init__(self, extracted: dict, reply: str = "Here is your reply.") -> None:
        super().__init__(reply=reply)
        self._extracted = extracted

    async def tool_call(self, messages, tools, **kw) -> LLMResult:
        from app.llm.base import ToolCall
        return LLMResult(content="",
                         tool_calls=[ToolCall("1", "extract_identifiers", self._extracted)])


@pytest.fixture(autouse=True)
def _reset():
    reset_store()
    set_llm(FakeLLM())
    auth_mod._attempts.clear()
    yield
    set_llm(None)


@pytest.fixture
async def store(_reset):
    s = get_store()
    await seed.seed_store(s)
    await seed.seed_admin(s)
    return s


@pytest.fixture
def client(_reset):
    with TestClient(app) as c:  # lifespan seeds the (reset) store
        r = c.post("/api/auth/login", json=ADMIN)
        assert r.status_code == 200
        # carry a CSRF token for mutation endpoints
        c._csrf = c.get("/api/auth/csrf").json()["csrf_token"]
        yield c


def parse_sse(text: str) -> list[dict]:
    events = []
    for line in text.splitlines():
        if line.startswith("data:"):
            events.append(json.loads(line[len("data:"):].strip()))
    return events


async def run_agent(store, message: str, *, hints: dict | None = None,
                    llm: LLMProvider | None = None):
    """Drive the agent graph directly and return the finished AgentRun."""
    conv = await store.create_conversation(Conversation())
    trace = TraceService(store)
    run = await trace.start_run(conv.id, message)
    deps = AgentDeps(store=store, llm=llm or FakeLLM(), settings=get_settings(),
                     trace=trace, emit=_noop_emit)
    graph = build_graph(deps)
    await graph.ainvoke({"run_id": run.id, "conversation_id": conv.id,
                         "raw_query": message, "client_hints": hints or {}, "errors": []})
    return await store.get_run(run.id)


async def _noop_emit(_type: str, _data: dict) -> None:
    return None
