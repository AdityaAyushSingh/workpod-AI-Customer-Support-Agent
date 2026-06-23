"""API-level resilience: bad input, unavailable LLM, and a crash mid-run all fail safe."""

from __future__ import annotations

import app.api.routes_chat as routes_chat
from tests.conftest import parse_sse


def test_empty_message_rejected(client):
    assert client.post("/api/chat", json={"message": "   "}).status_code == 422


def test_missing_message_field_rejected(client):
    assert client.post("/api/chat", json={}).status_code == 422


def test_llm_unconfigured_returns_503(client, monkeypatch):
    def raiser():
        raise RuntimeError("GROQ_API_KEY is required")

    monkeypatch.setattr(routes_chat, "get_llm", raiser)
    r = client.post("/api/chat", json={"message": "refund ORD-50001"})
    assert r.status_code == 503


def test_agent_crash_escalates_over_sse(client, monkeypatch):
    """If the graph blows up mid-run, the stream still ends cleanly: an error event plus a
    `done` with ESCALATED — never a silent approval."""

    class ExplodingGraph:
        async def ainvoke(self, _state):
            raise RuntimeError("simulated catastrophic failure")

    monkeypatch.setattr(routes_chat, "build_graph", lambda _deps: ExplodingGraph())

    events = parse_sse(
        client.post(
            "/api/chat",
            json={"message": "refund ORD-50001", "email": "alice.johnson@example.com",
                  "order_id": "ORD-50001", "zip": "94016"},
        ).text
    )
    types = [e["type"] for e in events]
    assert "error" in types
    done = next(e["data"] for e in events if e["type"] == "done")
    assert done["status"] == "ESCALATED"
    # And no APPROVED decision ever appeared.
    assert not any(e["type"] == "decision" and e["data"].get("outcome") == "APPROVED"
                   for e in events)
