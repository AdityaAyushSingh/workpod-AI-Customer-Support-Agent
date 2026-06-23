"""Audit helpers — append records and verify the tamper-evident hash chain."""

from __future__ import annotations

from app.data.models import AuditLog
from app.data.repository import DataStore
from app.data.store import GENESIS_HASH, _audit_hash


async def record(store: DataStore, actor: str, event: str, payload: dict,
                 run_id: str | None = None) -> AuditLog:
    return await store.append_audit(actor=actor, event=event, payload=payload, run_id=run_id)


async def verify_chain(store: DataStore) -> dict:
    """Recompute the chain and report whether it is intact (and where it broke)."""
    entries = await store.list_audit()
    prev = GENESIS_HASH
    for index, entry in enumerate(entries):
        expected = _audit_hash(prev, entry.payload, entry.created_at.isoformat())
        if entry.prev_hash != prev or entry.hash != expected:
            return {"valid": False, "length": len(entries), "broken_at": index}
        prev = entry.hash
    return {"valid": True, "length": len(entries), "broken_at": None}
