"""Full agent-graph tests — one assertion set per documented edge case."""

from __future__ import annotations

import pytest

from app.data.models import DecisionOutcome, RunStatus
from tests.conftest import FakeLLM, ScriptedLLM, run_agent

pytestmark = pytest.mark.asyncio


def _hints(email, order_id, zip_):
    return {"email": email, "order_id": order_id, "zip": zip_}


async def test_happy_path_approved(store):
    run = await run_agent(store, "I'd like a refund for ORD-50001",
                          hints=_hints("alice.johnson@example.com", "ORD-50001", "94016"))
    assert run.status == RunStatus.COMPLETED
    assert run.identity_verified is True
    assert run.decision.outcome == DecisionOutcome.APPROVED
    assert float(run.decision.amount) == 119.99
    # amount is server-derived and equals the order value (never client-supplied)
    order = await store.get_order("ORD-50001")
    assert float(order.order_value) == float(run.decision.amount)
    assert order.refunded is True


async def test_fraud_flagged_denied(store):
    run = await run_agent(store, "refund ORD-50003",
                          hints=_hints("carlos.mendez@example.com", "ORD-50003", "60601"))
    assert run.decision.outcome == DecisionOutcome.DENIED
    assert "fraud" in run.decision.reason_summary.lower()


async def test_expired_window_denied(store):
    run = await run_agent(store, "refund ORD-50002",
                          hints=_hints("bob.smith@example.com", "ORD-50002", "10001"))
    assert run.decision.outcome == DecisionOutcome.DENIED
    assert "refund_window" in run.policy.failed_rules


async def test_digital_downloaded_denied(store):
    run = await run_agent(store, "refund ORD-50004",
                          hints=_hints("dana.lee@example.com", "ORD-50004", "73301"))
    assert run.decision.outcome == DecisionOutcome.DENIED
    assert "digital_download" in run.policy.failed_rules


async def test_refund_limit_denied(store):
    run = await run_agent(store, "refund ORD-50005",
                          hints=_hints("ethan.brown@example.com", "ORD-50005", "30301"))
    assert run.decision.outcome == DecisionOutcome.DENIED
    assert "refund_limit" in run.policy.failed_rules


async def test_not_delivered_denied(store):
    run = await run_agent(store, "refund ORD-50006",
                          hints=_hints("fiona.garcia@example.com", "ORD-50006", "85001"))
    assert run.decision.outcome == DecisionOutcome.DENIED
    assert "delivered" in run.policy.failed_rules


async def test_new_account_high_value_escalates(store):
    run = await run_agent(store, "refund ORD-50012",
                          hints=_hints("jack.miller@example.com", "ORD-50012", "75201"))
    assert run.status == RunStatus.ESCALATED
    assert run.decision is None
    assert run.review is not None


async def test_identity_mismatch_escalates_not_denied(store):
    run = await run_agent(store, "refund ORD-50001",
                          hints=_hints("alice.johnson@example.com", "ORD-50001", "00000"))
    assert run.status == RunStatus.ESCALATED
    assert run.identity_verified is False
    assert run.decision is None  # never auto-denied on identity failure


async def test_multiple_match_escalates(store):
    # Name-only lookup matches two "John Doe" customers → human review.
    run = await run_agent(store, "I'm John Doe and I want a refund",
                          llm=ScriptedLLM({"name": "John Doe", "confidence": 0.6}))
    assert run.status == RunStatus.ESCALATED
    assert run.review is not None


async def test_order_not_found(store):
    run = await run_agent(store, "refund ORD-99999",
                          hints=_hints("alice.johnson@example.com", "ORD-99999", "94016"))
    assert run.status == RunStatus.COMPLETED
    assert run.decision is None  # not found → no decision, no enumeration


async def test_clarify_when_no_identifiers(store):
    run = await run_agent(store, "I want my money back please")
    assert run.status == RunStatus.COMPLETED
    assert run.decision is None


async def test_replay_is_idempotent(store):
    first = await run_agent(store, "refund ORD-50001",
                            hints=_hints("alice.johnson@example.com", "ORD-50001", "94016"))
    assert first.decision.outcome == DecisionOutcome.APPROVED
    # Second request for the same order must not produce a second refund.
    second = await run_agent(store, "refund ORD-50001 again",
                             hints=_hints("alice.johnson@example.com", "ORD-50001", "94016"))
    refunds = [r for r in await store.list_refunds_for_customer(
        (await store.find_customers_by_email("alice.johnson@example.com"))[0].id)
        if r.order_id == "ORD-50001"]
    assert len(refunds) == 1  # exactly one refund ever processed
    assert second.decision.idempotency_key == first.decision.idempotency_key


async def test_seeded_already_refunded_denied_as_replay(store):
    run = await run_agent(store, "refund ORD-50013",
                          hints=_hints("karen.white@example.com", "ORD-50013", "80201"))
    assert run.decision.outcome == DecisionOutcome.DENIED
    assert "already been refunded" in run.decision.reason_summary.lower()


async def test_llm_down_still_approves_with_hints(store):
    # LLM failure is non-fatal: regex + client hints carry the run; decision still code-only.
    run = await run_agent(store, "refund ORD-50001",
                          hints=_hints("alice.johnson@example.com", "ORD-50001", "94016"),
                          llm=FakeLLM(fail=True))
    assert run.decision.outcome == DecisionOutcome.APPROVED


async def test_tool_failure_routes_to_review_not_deny(store, monkeypatch):
    # Force a deterministic tool to fail → fail closed to human review + ErrorLog.
    import app.agent.tools as tools_mod

    def boom(*a, **k):
        raise RuntimeError("simulated tool outage")

    monkeypatch.setattr(tools_mod, "compute_trust_karma_score", boom)
    run = await run_agent(store, "refund ORD-50001",
                          hints=_hints("alice.johnson@example.com", "ORD-50001", "94016"))
    assert run.status == RunStatus.ESCALATED
    assert run.decision is None  # never approved/denied on tool failure
    assert any(e.scope == "tool" for e in run.errors)
