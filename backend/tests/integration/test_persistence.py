"""SQLite persistence tests — data survives a reconnect (i.e. a process restart)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.data import seed
from app.data.models import (
    AgentRun,
    Conversation,
    DecisionOutcome,
    RefundDecision,
    ToolExecution,
)
from app.data.sqlite_store import SqliteStore
from app.security import audit as audit_mod

pytestmark = pytest.mark.asyncio


def _db_path(tmp_path) -> str:
    return str(tmp_path / "test.db")


async def test_seed_persists_across_reconnect(tmp_path):
    path = _db_path(tmp_path)

    s1 = SqliteStore(path)
    await s1.connect()
    assert s1.seeded is False
    await seed.seed_store(s1)
    await seed.seed_admin(s1)
    stats1 = await s1.stats()
    assert stats1["customers"] == 15 and stats1["orders"] == 56
    await s1.close()

    # Reopen the same file with a brand-new store object = a restart.
    s2 = SqliteStore(path)
    await s2.connect()
    assert s2.seeded is True  # detected from existing rows
    stats2 = await s2.stats()
    assert stats2["customers"] == 15 and stats2["orders"] == 56
    # Re-seeding is a no-op (no duplicates).
    await seed.seed_store(s2)
    assert (await s2.stats())["customers"] == 15
    await s2.close()


async def test_crm_lookups_and_refund_flag_persist(tmp_path):
    path = _db_path(tmp_path)
    s1 = SqliteStore(path)
    await s1.connect()
    await seed.seed_store(s1)
    cust = (await s1.find_customers_by_email("alice.johnson@example.com"))[0]
    assert cust.customer_id == "CUST-1001"
    await s1.mark_order_refunded("ORD-50001")
    await s1.close()

    s2 = SqliteStore(path)
    await s2.connect()
    assert (await s2.get_order("ORD-50001")).refunded is True
    assert (await s2.get_customer_by_customer_id("CUST-1001")).name == "Alice Johnson"
    await s2.close()


async def test_run_with_subrecords_round_trips(tmp_path):
    path = _db_path(tmp_path)
    s1 = SqliteStore(path)
    await s1.connect()
    await seed.seed_store(s1)

    conv = await s1.create_conversation(Conversation())
    run = await s1.create_run(AgentRun(conversation_id=conv.id, user_message="refund please"))
    await s1.add_tool_execution(ToolExecution(
        run_id=run.id, name="get_order_information", input={"order_id": "ORD-50001"},
        output={"found": True, "order_value": 119.99}, duration_ms=3))
    decision = RefundDecision(
        run_id=run.id, outcome=DecisionOutcome.APPROVED, amount=Decimal("119.99"),
        reason_summary="approved", customer_reply="done", idempotency_key="refund:ORD-50001",
        processed=True)
    run.decision = decision
    await s1.set_decision(decision)
    await s1.update_run(run)
    await s1.close()

    s2 = SqliteStore(path)
    await s2.connect()
    fetched = await s2.get_run(run.id)
    assert fetched is not None
    assert len(fetched.tools) == 1
    assert fetched.tools[0].name == "get_order_information"
    assert fetched.tools[0].input["order_id"] == "ORD-50001"
    assert fetched.decision.outcome == DecisionOutcome.APPROVED
    assert fetched.decision.amount == Decimal("119.99")  # Decimal preserved
    # Idempotency lookup works after restart.
    assert (await s2.get_decision_by_idempotency_key("refund:ORD-50001")).id == decision.id
    await s2.close()


async def test_audit_chain_persists_and_detects_tampering(tmp_path):
    path = _db_path(tmp_path)
    s1 = SqliteStore(path)
    await s1.connect()
    await seed.seed_store(s1)
    await s1.append_audit(actor="engine", event="DECISION_FINALIZED",
                          payload={"outcome": "APPROVED"})
    await s1.close()

    s2 = SqliteStore(path)
    await s2.connect()
    assert (await audit_mod.verify_chain(s2))["valid"] is True

    # Tamper directly in the database, then re-verify.
    await s2._db.execute("UPDATE audit SET payload=? WHERE event='DECISION_FINALIZED'",
                         ('{"outcome": "DENIED"}',))
    await s2._db.commit()
    result = await audit_mod.verify_chain(s2)
    assert result["valid"] is False
    assert result["broken_at"] is not None
    await s2.close()
