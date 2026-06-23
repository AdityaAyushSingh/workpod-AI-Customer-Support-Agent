"""The airtight decision gate — `finalize_decision()`.

This is the **single authoritative writer** of a refund outcome and amount. It is a pure
function of *verified* inputs (identity, policy result, fraud routing, order state). The LLM
has no path to it. APPROVED is an **allowlist**: it requires every gate to pass. Anything
missing, errored, or ambiguous is never approved — it is denied with a concrete reason or
routed to human review (fail-closed).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from app.data.models import DecisionOutcome, Order
from app.fraud.assessor import RiskRouting
from app.policy.engine import PolicyResult
from app.security.idempotency import make_key


@dataclass
class GateContext:
    identity_verified: bool
    policy_result: PolicyResult
    risk_routing: RiskRouting
    risk_rationale: str
    order: Order


@dataclass
class GateDecision:
    outcome: DecisionOutcome
    amount: Decimal | None
    reason_summary: str
    failed_gates: list[str] = field(default_factory=list)
    idempotency_key: str = ""
    route: str = "review"  # approve | deny | review

    def as_dict(self) -> dict:
        return {
            "outcome": self.outcome.value,
            "amount": float(self.amount) if self.amount is not None else None,
            "reason_summary": self.reason_summary,
            "failed_gates": self.failed_gates,
            "route": self.route,
        }


def _allowlist_status(ctx: GateContext) -> list[str]:
    """Return the list of gates that are NOT satisfied (empty list ⇒ approvable)."""
    failed: list[str] = []
    if not ctx.identity_verified:
        failed.append("identity_verified")
    if not ctx.policy_result.passed:
        failed.append("policy")
    if ctx.risk_routing != RiskRouting.CONTINUE:
        failed.append("fraud_risk")
    if ctx.order.refunded:
        failed.append("not_already_refunded")
    if ctx.policy_result.soft_flags:
        failed.append("soft_review:" + ",".join(ctx.policy_result.soft_flags))
    amount = ctx.order.order_value
    if not (Decimal("0") < amount <= ctx.order.order_value):
        failed.append("amount_bounds")
    return failed


def finalize_decision(ctx: GateContext) -> GateDecision:
    key = make_key(ctx.order.order_id)
    failed = _allowlist_status(ctx)

    # ---- Hard DENY paths (concrete justification required) ------------------
    # Fraud denial only when identity is verified (otherwise we cannot attribute it).
    if ctx.identity_verified and ctx.risk_routing == RiskRouting.DENY_FRAUD:
        return GateDecision(DecisionOutcome.DENIED, None,
                            f"Denied for fraud risk. {ctx.risk_rationale}",
                            failed, key, "deny")

    if ctx.identity_verified and ctx.order.refunded:
        return GateDecision(DecisionOutcome.DENIED, None,
                            "This order has already been refunded (replay prevented).",
                            failed, key, "deny")

    if ctx.identity_verified and not ctx.policy_result.passed:
        reasons = ", ".join(ctx.policy_result.failed_rules) or "policy violation"
        return GateDecision(DecisionOutcome.DENIED, None,
                            f"Denied by refund policy: {reasons}.",
                            failed, key, "deny")

    # ---- APPROVE only if the ENTIRE allowlist passes ------------------------
    if not failed:
        amount = ctx.order.order_value
        return GateDecision(DecisionOutcome.APPROVED, amount,
                            f"Approved: all checks passed. Refund of {amount} authorised.",
                            [], key, "approve")

    # ---- Everything else is uncertainty → HUMAN REVIEW (never auto-deny) ----
    reason = "Routed to human review: " + ", ".join(failed)
    return GateDecision(DecisionOutcome.ESCALATED, None, reason, failed, key, "review")
