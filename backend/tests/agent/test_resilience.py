"""Resilience / error-path tests.

These prove the system fails *closed* and *safe* under faults: a failing tool, a dead LLM,
garbage extraction, malformed input, concurrent load, and tampered audit data. The invariant
throughout: nothing is ever auto-approved on an error, and uncertainty escalates to human
review (never an auto-deny), with an ErrorLog recorded.
"""

from __future__ import annotations

import asyncio

import pytest

import app.agent.tools as tools_mod
from app.data.models import DecisionOutcome, RunStatus
from app.policy import engine as policy_engine
from app.security import audit as audit_mod
from tests.conftest import FakeLLM, ScriptedLLM, run_agent

pytestmark = pytest.mark.asyncio

HINTS = {"email": "alice.johnson@example.com", "order_id": "ORD-50001", "zip": "94016"}

# The deterministic tools each node invokes directly (policy_evaluation is exercised via the
# engine below, since the node computes the PolicyResult from policy_engine.evaluate).
DIRECT_TOOLS = [
    "get_customer_profile",
    "get_order_information",
    "verify_customer_identity",
    "check_fraud_status",
    "compute_trust_karma_score",
    "predict_fraud_risk",
    "detect_fraud_patterns",
    "check_refund_window",
    "validate_refund_history",
    "generate_final_decision",
]


@pytest.mark.parametrize("tool_name", DIRECT_TOOLS)
async def test_any_tool_failure_fails_closed(store, monkeypatch, tool_name):
    def boom(*a, **k):
        raise RuntimeError(f"{tool_name} outage")

    monkeypatch.setattr(tools_mod, tool_name, boom)
    run = await run_agent(store, "refund ORD-50001", hints=HINTS)

    assert run.status == RunStatus.ESCALATED, f"{tool_name} failure should escalate"
    assert run.decision is None, f"{tool_name} failure must never produce a decision"
    assert any(e.scope == "tool" for e in run.errors)
    assert run.review is not None


async def test_policy_engine_failure_fails_closed(store, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("policy engine outage")

    monkeypatch.setattr(policy_engine, "evaluate", boom)
    run = await run_agent(store, "refund ORD-50001", hints=HINTS)
    assert run.status == RunStatus.ESCALATED
    assert run.decision is None


async def test_llm_completely_down_with_hints_still_decides(store):
    # LLM dead for extraction, reasoning AND reply — regex + hints carry it; decision is code.
    run = await run_agent(store, "refund ORD-50001", hints=HINTS, llm=FakeLLM(fail=True))
    assert run.decision.outcome == DecisionOutcome.APPROVED
    assert run.decision.customer_reply  # falls back to a templated reply, never blank
    assert any(e.scope == "llm" for e in run.errors)  # the LLM failures were logged


async def test_llm_down_no_identifiers_clarifies_not_crashes(store):
    run = await run_agent(store, "I want my money back", llm=FakeLLM(fail=True))
    assert run.status == RunStatus.COMPLETED
    assert run.decision is None  # asks for info; no crash, no approval


async def test_garbage_extraction_is_validated_away(store):
    # The model returns junk identifiers; strict validation drops them all → clarify.
    junk = ScriptedLLM({"email": "not-an-email", "order_id": "DROP TABLE orders",
                        "zip": "abcde", "confidence": "totally"})
    run = await run_agent(store, "refund my thing", llm=junk)
    assert run.status == RunStatus.COMPLETED
    assert run.decision is None


async def test_malformed_unicode_input_does_not_crash(store):
    run = await run_agent(store, " #@!$%^&*() \x07\x08 réfund pls 🤖", hints={})
    assert run.status in (RunStatus.COMPLETED, RunStatus.ESCALATED)
    assert run.decision is None


async def test_concurrent_runs_stay_consistent(store):
    cases = [
        ("ORD-50001", "alice.johnson@example.com", "94016", DecisionOutcome.APPROVED),
        ("ORD-50002", "bob.smith@example.com", "10001", DecisionOutcome.DENIED),
        ("ORD-50003", "carlos.mendez@example.com", "60601", DecisionOutcome.DENIED),
        ("ORD-50006", "fiona.garcia@example.com", "85001", DecisionOutcome.DENIED),
    ]
    runs = await asyncio.gather(*[
        run_agent(store, f"refund {oid}", hints={"email": em, "order_id": oid, "zip": z})
        for oid, em, z, _ in cases
    ])
    for run, (_, _, _, expected) in zip(runs, cases, strict=True):
        assert run.decision.outcome == expected

    # The hash-chained audit survived concurrent appends.
    assert (await audit_mod.verify_chain(store))["valid"] is True


async def test_tampered_audit_is_detected(store):
    await run_agent(store, "refund ORD-50001", hints=HINTS)
    entries = await store.list_audit()
    assert len(entries) >= 2
    # Tamper with a committed entry's payload.
    target = len(entries) // 2
    entries[target].payload = {"tampered": True}
    result = await audit_mod.verify_chain(store)
    assert result["valid"] is False
    assert result["broken_at"] == target


async def test_unverified_identity_never_auto_denied(store):
    # Wrong ZIP → identity fails → escalation, not a denial (uncertainty is not guilt).
    run = await run_agent(store, "refund ORD-50001",
                          hints={"email": "alice.johnson@example.com",
                                 "order_id": "ORD-50001", "zip": "00000"})
    assert run.status == RunStatus.ESCALATED
    assert run.decision is None
