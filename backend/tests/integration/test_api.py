"""API integration tests: auth, chat (SSE), admin reads, and the human-review loop."""

from __future__ import annotations

from tests.conftest import ADMIN, parse_sse


def _chat(client, message, **fields):
    r = client.post("/api/chat", json={"message": message, **fields})
    assert r.status_code == 200
    return parse_sse(r.text)


def _types(events):
    return [e["type"] for e in events]


def _event(events, etype):
    return next((e["data"] for e in events if e["type"] == etype), None)


# --------------------------------------------------------------------- health/auth
def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["store"]["customers"] == 15


def test_login_bad_credentials(client):
    r = client.post("/api/auth/login", json={"email": ADMIN["email"], "password": "nope"})
    assert r.status_code == 401


def test_admin_requires_auth():
    # A bare client with no cookie is unauthorized.
    from fastapi.testclient import TestClient

    from app.main import app
    with TestClient(app) as c:
        assert c.get("/api/admin/overview").status_code == 401


def test_csrf_issued(client):
    assert "." in client.get("/api/auth/csrf").json()["csrf_token"]


# --------------------------------------------------------------------- chat SSE
def test_chat_happy_path_approved(client):
    events = _chat(client, "I'd like a refund for ORD-50001",
                   email="alice.johnson@example.com", order_id="ORD-50001", zip="94016")
    types = _types(events)
    assert "tool" in types and "risk" in types and "policy" in types
    decision = _event(events, "decision")
    assert decision["outcome"] == "APPROVED"
    assert decision["amount"] == 119.99
    assert _event(events, "message")["content"]


def test_chat_fraud_denied(client):
    events = _chat(client, "refund ORD-50003",
                   email="carlos.mendez@example.com", order_id="ORD-50003", zip="60601")
    assert _event(events, "decision")["outcome"] == "DENIED"


def test_chat_oversized_message_422(client):
    r = client.post("/api/chat", json={"message": "x" * 5000})
    assert r.status_code == 422


# --------------------------------------------------------------------- admin reads
def test_admin_overview_and_conversations(client):
    _chat(client, "refund ORD-50001", email="alice.johnson@example.com",
          order_id="ORD-50001", zip="94016")
    overview = client.get("/api/admin/overview").json()
    assert overview["runs"] >= 1 and overview["approved"] >= 1

    convs = client.get("/api/conversations").json()
    assert len(convs) >= 1
    detail = client.get(f"/api/conversations/{convs[0]['id']}").json()
    assert detail["runs"] and detail["runs"][0]["decision"]["outcome"] == "APPROVED"


def test_admin_decisions_and_tool_logs(client):
    _chat(client, "refund ORD-50002", email="bob.smith@example.com",
          order_id="ORD-50002", zip="10001")
    decisions = client.get("/api/admin/decisions").json()
    assert any(d["outcome"] == "DENIED" for d in decisions)
    assert len(client.get("/api/admin/tool-logs").json()) > 0


def test_fraud_overview(client):
    fo = client.get("/api/admin/fraud-overview").json()
    assert len(fo["customer_karma"]) == 15
    assert "karma_bands" in fo


def test_audit_chain_valid(client):
    _chat(client, "refund ORD-50001", email="alice.johnson@example.com",
          order_id="ORD-50001", zip="94016")
    assert client.post("/api/admin/audit/verify").json()["valid"] is True
    assert len(client.get("/api/admin/audit").json()) >= 1


def test_policy_doc_public():
    from fastapi.testclient import TestClient

    from app.main import app
    with TestClient(app) as c:
        assert len(c.get("/api/policy").json()["markdown"]) > 100


# --------------------------------------------------------------------- voice
def test_voice_config_default_web_speech(client):
    cfg = client.get("/api/voice/config").json()
    assert cfg["provider"] == "web_speech"


def test_voice_tts_unsupported_on_web_speech(client):
    # Default provider does TTS in the browser → server TTS is a 400.
    assert client.post("/api/voice/tts", json={"text": "hello"}).status_code == 400


def test_voice_session_default(client):
    r = client.post("/api/voice/session")
    assert r.status_code == 200 and r.json()["provider"] == "web_speech"


# --------------------------------------------------------------------- review loop
def test_human_review_resolve_approves(client):
    # New-account high-value escalates → lands in the queue.
    _chat(client, "refund ORD-50012", email="jack.miller@example.com",
          order_id="ORD-50012", zip="75201")
    queue = client.get("/api/admin/review-queue").json()
    assert len(queue) == 1
    run_id = queue[0]["run"]["id"]

    # Resolving requires a CSRF token.
    no_csrf = client.post(f"/api/admin/review/{run_id}/resolve",
                          json={"decision": "APPROVE", "notes": "verified by phone"})
    assert no_csrf.status_code == 403

    resolved = client.post(
        f"/api/admin/review/{run_id}/resolve",
        json={"decision": "APPROVE", "notes": "verified by phone"},
        headers={"X-CSRF-Token": client._csrf})
    assert resolved.status_code == 200
    body = resolved.json()
    assert body["outcome"] == "APPROVED" and body["amount"] == 799.0

    # Queue is now empty; the decision shows as human-decided.
    assert client.get("/api/admin/review-queue").json() == []
    decisions = client.get("/api/admin/decisions").json()
    assert any(d["decided_by"].startswith("human:") for d in decisions)
