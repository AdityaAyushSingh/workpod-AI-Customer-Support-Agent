"""Human-review queue + resolution.

The uncertainty sink: escalated runs land here with full context. An admin resolves a case,
which writes an immutable `RefundDecision` (decided_by `human:{email}`), resolves the
`ReviewCase`, closes the run, and appends a `REVIEW_RESOLVED` audit entry. Approvals are
still bounded and replay-safe (one refund per order).
"""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, HTTPException, status

from app.agent.tools import GET_ORDER_INFORMATION
from app.data.models import (
    DecisionOutcome,
    RefundDecision,
    RefundRecord,
    ReviewStatus,
    RunStatus,
    utcnow,
)
from app.deps import AdminDep, CsrfDep, DbDep
from app.schemas.admin import ReviewResolveRequest
from app.security import audit as audit_mod
from app.security.idempotency import existing_decision, make_key

router = APIRouter(prefix="/api/admin", tags=["review"])


def _order_context(run) -> dict | None:
    """Pull the order_id + value from the run's GET_ORDER_INFORMATION tool log."""
    for tool in run.tools:
        if tool.name == GET_ORDER_INFORMATION and tool.output and tool.output.get("found"):
            return {"order_id": tool.output["order_id"],
                    "order_value": tool.output["order_value"]}
    return None


@router.get("/review-queue")
async def review_queue(_: str = AdminDep, store=DbDep) -> list[dict]:
    cases = await store.list_review_cases()
    out = []
    for case in cases:
        if case.status != ReviewStatus.PENDING:
            continue
        run = await store.get_run(case.run_id)
        conv = await store.get_conversation(run.conversation_id) if run else None
        customer = await store.get_customer(conv.customer_id) if conv and conv.customer_id else None
        out.append({
            "review": case.model_dump(),
            "run": {
                "id": run.id if run else None,
                "user_message": run.user_message if run else None,
                "identity_verified": run.identity_verified if run else None,
                "injection_flags": run.injection_flags if run else [],
                "risk": run.risk.model_dump() if run and run.risk else None,
                "policy": run.policy.model_dump() if run and run.policy else None,
                "order": _order_context(run) if run else None,
            },
            "customer": {"customer_id": customer.customer_id, "name": customer.name,
                         "tier": customer.tier.value} if customer else None,
        })
    return out


@router.post("/review/{run_id}/resolve")
async def resolve_review(run_id: str, body: ReviewResolveRequest, admin: str = AdminDep,
                         _csrf: None = CsrfDep, store=DbDep) -> dict:
    run = await store.get_run(run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found")
    case = await store.get_review_case_by_run(run_id)
    if case is None or case.status != ReviewStatus.PENDING:
        raise HTTPException(status.HTTP_409_CONFLICT, "No pending review for this run")

    order_ctx = _order_context(run)

    if body.decision == "APPROVE":
        if not order_ctx:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                "Cannot approve: no verified order on this case")
        order_id = order_ctx["order_id"]
        # Replay-safe: never refund the same order twice.
        prior = await existing_decision(store, order_id)
        if prior is not None:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                "This order already has a decision (replay prevented)")
        order = await store.get_order(order_id)
        if order is None or order.refunded:
            raise HTTPException(status.HTTP_409_CONFLICT, "Order already refunded")
        amount = Decimal(str(order_ctx["order_value"]))
        await store.mark_order_refunded(order_id)
        conv = await store.get_conversation(run.conversation_id)
        if conv and conv.customer_id:
            await store.add_refund_record(RefundRecord(
                customer_id=conv.customer_id, order_id=order_id, amount=amount,
                reason=f"human-approved: {body.notes or 'reviewed'}"))
        decision = RefundDecision(
            run_id=run.id, outcome=DecisionOutcome.APPROVED, amount=amount,
            reason_summary=f"Approved on human review. {body.notes}".strip(),
            customer_reply=f"Your refund of {amount} has been approved after review.",
            idempotency_key=make_key(order_id), processed=True,
            decided_by=f"human:{admin}")
    else:  # DENY
        order_id = order_ctx["order_id"] if order_ctx else "unknown"
        decision = RefundDecision(
            run_id=run.id, outcome=DecisionOutcome.DENIED, amount=None,
            reason_summary=f"Denied on human review. {body.notes}".strip(),
            customer_reply="After review, your refund request was not approved.",
            idempotency_key=make_key(f"{order_id}:{run.id}"), processed=False,
            decided_by=f"human:{admin}")

    run.decision = decision
    await store.set_decision(decision)

    case.status = ReviewStatus.APPROVED if body.decision == "APPROVE" else ReviewStatus.DENIED
    case.resolved_by = admin
    case.resolution = body.notes
    case.resolved_at = utcnow()
    run.review = case
    await store.update_review_case(case)

    run.status = RunStatus.COMPLETED
    run.finished_at = utcnow()
    await store.update_run(run)

    await audit_mod.record(store, actor=f"human:{admin}", event="REVIEW_RESOLVED",
                           payload={"decision": body.decision,
                                    "outcome": decision.outcome.value,
                                    "amount": float(decision.amount) if decision.amount else None,
                                    "run_id": run.id}, run_id=run.id)
    return {"ok": True, "outcome": decision.outcome.value,
            "amount": float(decision.amount) if decision.amount else None}
