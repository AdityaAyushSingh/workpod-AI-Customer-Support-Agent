"""The 11 deterministic, tool-verified operations + a traced executor.

Every tool is a plain function returning a JSON-able dict. `run_tool` wraps a call with
timing, attempts, retry-with-backoff, trace persistence, and an SSE event — so each of the
11 tools shows up in the admin tool-execution log with its duration and status. None of
these touch the LLM; the agent's decision is computed only from their return values.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from time import perf_counter
from typing import Any

from app.crm.service import lookup_customer, mask_email
from app.data.models import AgentRun, Customer, Order, ToolExecution, ToolStatus
from app.fraud import karma as karma_mod
from app.fraud import patterns as patterns_mod
from app.fraud import risk as risk_mod
from app.policy import engine as policy_engine
from app.policy import rules as policy_rules
from app.security import identity as identity_mod
from app.security.decision_gate import GateContext, GateDecision, finalize_decision

# Canonical tool names (also shown in the dashboard).
GET_CUSTOMER_PROFILE = "get_customer_profile"
GET_ORDER_INFORMATION = "get_order_information"
VERIFY_CUSTOMER_IDENTITY = "verify_customer_identity"
CHECK_REFUND_WINDOW = "check_refund_window"
VALIDATE_REFUND_HISTORY = "validate_refund_history"
CHECK_FRAUD_STATUS = "check_fraud_status"
COMPUTE_TRUST_KARMA_SCORE = "compute_trust_karma_score"
PREDICT_FRAUD_RISK = "predict_fraud_risk"
DETECT_FRAUD_PATTERNS = "detect_fraud_patterns"
POLICY_EVALUATION = "policy_evaluation"
GENERATE_FINAL_DECISION = "generate_final_decision"


# --------------------------------------------------------------------------- executor
async def run_tool(
    deps,  # AgentDeps (avoid import cycle)
    run: AgentRun,
    name: str,
    input_payload: dict[str, Any],
    fn: Callable[[], Awaitable[Any] | Any],
    *,
    retries: int = 0,
    backoff: float = 0.2,
) -> Any:
    """Execute `fn`, recording a ToolExecution and emitting a `tool` SSE event.

    On failure it retries up to `retries` times; if still failing it records a FAILURE
    execution and re-raises so the node can route to human review (never deny-on-error).
    """
    attempts = 0
    last_exc: Exception | None = None
    while attempts <= retries:
        attempts += 1
        t0 = perf_counter()
        try:
            result = fn()
            if asyncio.iscoroutine(result):
                result = await result
            duration_ms = int((perf_counter() - t0) * 1000)
            output = result if isinstance(result, dict) else {"value": result}
            rec = ToolExecution(
                run_id=run.id, name=name, input=input_payload, output=output,
                status=ToolStatus.SUCCESS, attempts=attempts, duration_ms=duration_ms,
            )
            await deps.trace.record_tool(run, rec)
            await deps.emit("tool", {
                "name": name, "status": "SUCCESS", "duration_ms": duration_ms,
                "attempts": attempts, "output": output,
            })
            return result
        except Exception as exc:  # noqa: BLE001 - re-raised after retries exhausted
            last_exc = exc
            if attempts <= retries:
                await asyncio.sleep(backoff * attempts)
                continue
            duration_ms = int((perf_counter() - t0) * 1000)
            rec = ToolExecution(
                run_id=run.id, name=name, input=input_payload, output=None,
                status=ToolStatus.FAILURE, error=str(exc), attempts=attempts,
                duration_ms=duration_ms,
            )
            await deps.trace.record_tool(run, rec)
            await deps.emit("tool", {
                "name": name, "status": "FAILURE", "duration_ms": duration_ms,
                "attempts": attempts, "error": str(exc),
            })
            raise
    raise last_exc  # pragma: no cover


# --------------------------------------------------------------------------- tools
async def get_customer_profile(store, *, customer_id=None, email=None, name=None) -> dict:
    matches, kind = await lookup_customer(store, customer_id=customer_id, email=email, name=name)
    return {
        "match_kind": kind,
        "match_count": len(matches),
        # PII stays masked here — it is only revealed after identity verification.
        "candidates": [
            {"customer_id": c.customer_id, "name": c.name, "email": mask_email(c.email),
             "tier": c.tier.value, "account_status": c.account_status.value}
            for c in matches
        ],
        "_internal_ids": [c.id for c in matches],
    }


async def get_order_information(store, customer: Customer, order_id: str) -> dict:
    order = await store.get_order(order_id)
    if not order or order.customer_id != customer.id:
        return {"found": False, "order_id": order_id}
    return {
        "found": True,
        "order_id": order.order_id,
        "product": order.product,
        "product_type": order.product_type.value,
        "order_value": float(order.order_value),
        "currency": order.currency,
        "delivery_status": order.delivery_status.value,
        "digital_downloaded": order.digital_downloaded,
        "refunded": order.refunded,
        "purchase_date": order.purchase_date.isoformat(),
    }


def verify_customer_identity(customer, order, email, zip_code) -> dict:
    result = identity_mod.verify_identity(customer, order, email, zip_code)
    return result.as_dict()


def check_refund_window(order: Order, now, days: int) -> dict:
    return policy_rules.within_refund_window(order, now, days).as_dict()


async def validate_refund_history(store, customer: Customer, now, max_refunds, months) -> dict:
    from datetime import timedelta

    window_start = now - timedelta(days=months * 30)
    refunds = await store.list_refunds_for_customer(customer.id)
    in_window = sum(1 for r in refunds if r.created_at >= window_start)
    rule = policy_rules.under_refund_limit(in_window, now, max_refunds, months)
    return {**rule.as_dict(), "refunds_in_window": in_window, "lifetime_refunds": len(refunds)}


def check_fraud_status(customer: Customer) -> dict:
    rule = policy_rules.account_not_fraud(customer)
    return {**rule.as_dict(), "account_status": customer.account_status.value}


def compute_trust_karma_score(customer: Customer, stats: dict, settings) -> dict:
    score, band, breakdown = karma_mod.compute_karma(customer, stats, settings)
    return {"karma_score": score, "karma_band": band.value, "breakdown": breakdown}


def predict_fraud_risk(customer, order, stats, velocity_count, settings) -> dict:
    score, band, features = risk_mod.compute_fraud_risk(
        customer, order, stats, velocity_count, settings)
    return {"fraud_score": score, "fraud_band": band.value, "features": features}


def detect_fraud_patterns(customer, order, stats, velocity_count, identity_mismatch, settings) -> dict:
    matches = patterns_mod.detect_patterns(
        customer, order, stats, velocity_count, identity_mismatch, settings)
    return {"patterns": [m.as_dict() for m in matches],
            "high_severity": patterns_mod.has_high_severity(matches)}


async def policy_evaluation(store, customer: Customer, order: Order, settings) -> dict:
    data = await policy_engine.build_policy_input(store, customer, order)
    result = policy_engine.evaluate(data, settings)
    return result.as_dict()


def generate_final_decision(ctx: GateContext) -> GateDecision:
    return finalize_decision(ctx)
