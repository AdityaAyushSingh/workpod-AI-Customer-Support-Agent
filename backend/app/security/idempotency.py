"""Refund idempotency / replay protection.

Every refund decision is keyed by the order. The store enforces a unique key, and
`order.refunded` is the persistent replay guard. A repeated request for an already-decided
order returns the prior decision instead of processing a second refund.
"""

from __future__ import annotations

from app.data.models import RefundDecision
from app.data.repository import DataStore


def make_key(order_id: str) -> str:
    return f"refund:{order_id.strip().upper()}"


async def existing_decision(store: DataStore, order_id: str) -> RefundDecision | None:
    return await store.get_decision_by_idempotency_key(make_key(order_id))
