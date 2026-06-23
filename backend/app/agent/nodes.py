"""LangGraph nodes — the agent's executable workflow.

Each node does one thing, persists its trace, emits an SSE event, and returns a partial
state update. The branching is driven by `state["route"]`, set by the node and read by the
conditional edge in `graph.py`.

Security invariants enforced here:
- The customer message is wrapped as untrusted data before it ever reaches the LLM.
- Identity must be verified before any approval (mandatory gate).
- The decision is computed by `decision_gate` (code), never by the LLM.
- Tool/LLM failure and any uncertainty route to human review — never an auto-deny.
"""

from __future__ import annotations

import re

import structlog

from app.agent import prompts, tools
from app.agent.state import AgentDeps, AgentState
from app.data.models import (
    Customer,
    Message,
    PolicyEvaluation,
    RefundDecision,
    RefundRecord,
    RunStatus,
    utcnow,
)
from app.fraud.assessor import RiskRouting, assess
from app.policy import engine as policy_engine
from app.security import idempotency, injection
from app.security.decision_gate import GateContext
from app.security.validation import (
    validate_customer_id,
    validate_email,
    validate_order_id,
    validate_zip,
)

log = structlog.get_logger("agent")

# Search-style identifier patterns (the validation module's are anchored for exact checks).
_EMAIL_S = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_ORDER_S = re.compile(r"ORD-[A-Z0-9]{2,}", re.IGNORECASE)
_CUST_S = re.compile(r"CUST-\d{2,}", re.IGNORECASE)
_ZIP_S = re.compile(r"\b\d{5}\b")


def _regex_extract(text: str) -> dict:
    text = text or ""
    out: dict = {}
    if m := _EMAIL_S.search(text):
        out["email"] = m.group(0)
    if m := _ORDER_S.search(text):
        out["order_id"] = m.group(0)
    if m := _CUST_S.search(text):
        out["customer_id"] = m.group(0)
    if m := _ZIP_S.search(text):
        out["zip"] = m.group(0)
    return out


class RefundAgent:
    def __init__(self, deps: AgentDeps) -> None:
        self.deps = deps

    async def _run(self, state: AgentState):
        return await self.deps.store.get_run(state["run_id"])

    # ------------------------------------------------------------------ injection
    async def injection_guard(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "injection_guard"})
        raw = state["raw_query"]
        flags = injection.scan(raw)
        sanitized = injection.wrap_untrusted(raw[: self.deps.settings.max_message_chars])
        run = await self._run(state)
        run.injection_flags = injection.flag_names(flags)
        await self.deps.store.update_run(run)

        if flags:
            await self.deps.trace.audit(
                actor="customer", event="INJECTION_BLOCKED",
                payload={"flags": flags}, run_id=run.id)
        await self.deps.emit("status", {"node": "injection_guard",
                                        "flags": injection.flag_names(flags)})

        severe = injection.is_severe(flags)
        return {
            "sanitized_query": sanitized,
            "injection_flags": flags,
            "route": "human_review" if severe else "identify",
            "review_reason": ("Manipulation attempt detected; routed to human review."
                              if severe else state.get("review_reason", "")),
        }

    # ------------------------------------------------------------------ identify
    async def identify(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "identify"})
        sanitized = state["sanitized_query"]
        hints = state.get("client_hints", {})

        extracted = _regex_extract(state["raw_query"])
        confidence = 0.5
        try:
            result = await self.deps.llm.tool_call(
                messages=[
                    {"role": "system", "content": prompts.SYSTEM_PROMPT},
                    {"role": "user", "content": prompts.EXTRACT_PROMPT + "\n\n" + sanitized},
                ],
                tools=[prompts.EXTRACT_TOOL],
                tool_choice={"type": "function", "function": {"name": "extract_identifiers"}},
            )
            if result.tool_calls:
                args = result.tool_calls[0].arguments
                for k in ("email", "order_id", "customer_id", "name", "zip"):
                    if args.get(k):
                        extracted[k] = args[k]
                if isinstance(args.get("confidence"), int | float):
                    confidence = float(args["confidence"])
        except Exception as exc:  # noqa: BLE001 - LLM failure is non-fatal (regex fallback)
            run = await self._run(state)
            await self.deps.trace.add_error(run, "llm", f"identifier extraction failed: {exc}",
                                            retryable=True)

        # Structured client hints win when present (still re-verified later).
        for k in ("email", "order_id", "zip"):
            if hints.get(k):
                extracted[k] = hints[k]

        cleaned = {
            "email": validate_email(extracted.get("email")),
            "order_id": validate_order_id(extracted.get("order_id")),
            "customer_id": validate_customer_id(extracted.get("customer_id")),
            "zip": validate_zip(extracted.get("zip")),
            "name": (extracted.get("name") or "").strip()[:80] or None,
        }
        has_identifier = bool(cleaned["order_id"] or cleaned["email"]
                              or cleaned["customer_id"] or cleaned["name"])
        await self.deps.emit("status", {"node": "identify", "extracted": cleaned,
                                        "confidence": confidence})

        if not has_identifier:
            return {"extracted": cleaned, "confidence": confidence,
                    "outcome_kind": "clarify",
                    "clarify_need": "your order id (ORD-…) and the email on the order",
                    "route": "clarify"}
        return {"extracted": cleaned, "confidence": confidence, "route": "lookup"}

    # ------------------------------------------------------------------ lookup
    async def lookup(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "lookup"})
        run = await self._run(state)
        ex = state["extracted"]

        profile = await tools.run_tool(
            self.deps, run, tools.GET_CUSTOMER_PROFILE,
            {"customer_id": ex.get("customer_id"), "email": ex.get("email"),
             "name": ex.get("name")},
            lambda: tools.get_customer_profile(
                self.deps.store, customer_id=ex.get("customer_id"),
                email=ex.get("email"), name=ex.get("name")),
        )

        if profile["match_count"] == 0:
            return {"outcome_kind": "not_found", "route": "not_found"}
        if profile["match_count"] > 1:
            return {"outcome_kind": "review",
                    "review_reason": "Multiple customers match the provided details.",
                    "route": "human_review"}

        customer = await self.deps.store.get_customer(profile["_internal_ids"][0])
        conv = await self.deps.store.get_conversation(state["conversation_id"])
        if conv and not conv.customer_id:
            conv.customer_id = customer.id
            await self.deps.store.update_conversation(conv)
        if not ex.get("order_id"):
            return {"customer": customer, "outcome_kind": "clarify",
                    "clarify_need": "your order id (looks like ORD-50001)",
                    "route": "clarify"}

        order_info = await tools.run_tool(
            self.deps, run, tools.GET_ORDER_INFORMATION, {"order_id": ex["order_id"]},
            lambda: tools.get_order_information(self.deps.store, customer, ex["order_id"]),
        )
        if not order_info["found"]:
            return {"customer": customer, "outcome_kind": "not_found", "route": "not_found"}

        order = await self.deps.store.get_order(ex["order_id"])
        return {"customer": customer, "order": order, "route": "verify_identity"}

    # ------------------------------------------------------------------ verify identity
    async def verify_identity(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "verify_identity"})
        run = await self._run(state)
        customer: Customer = state["customer"]
        order = state["order"]
        ex = state["extracted"]

        res = await tools.run_tool(
            self.deps, run, tools.VERIFY_CUSTOMER_IDENTITY,
            {"email": ex.get("email"), "zip": ex.get("zip")},
            lambda: tools.verify_customer_identity(customer, order, ex.get("email"),
                                                   ex.get("zip")),
        )
        verified = res["verified"]
        mismatches = res["mismatches"]
        run.identity_verified = verified
        await self.deps.store.update_run(run)

        conflicts = [m for m in mismatches if m != "zip_missing"]
        if verified:
            # Replay short-circuit: an already-decided / already-refunded order skips
            # fresh fraud/policy scoring and goes straight to the (idempotent) gate.
            prior = await idempotency.existing_decision(self.deps.store, order.order_id)
            route = "decide" if (order.refunded or prior is not None) else "risk_assessment"
        elif conflicts:
            await self.deps.trace.audit(actor="customer", event="IDENTITY_MISMATCH",
                                        payload={"mismatches": mismatches}, run_id=run.id)
            route = "human_review"
        else:  # only a missing factor → ask for it
            route = "clarify"

        return {
            "identity_verified": verified,
            "identity_result": res,
            "identity_mismatch": bool(conflicts),
            "outcome_kind": "clarify" if route == "clarify" else state.get("outcome_kind", ""),
            "clarify_need": "the 5-digit shipping ZIP code on the order" if route == "clarify"
                            else state.get("clarify_need", ""),
            "review_reason": "Identity could not be verified." if route == "human_review"
                             else state.get("review_reason", ""),
            "route": route,
        }

    # ------------------------------------------------------------------ risk
    async def risk_assessment(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "risk_assessment"})
        run = await self._run(state)
        customer: Customer = state["customer"]
        order = state["order"]
        settings = self.deps.settings

        # Record this request's timestamp, then measure velocity (incl. this one).
        await self.deps.store.record_refund_request(customer.id)
        velocity_count = await self.deps.store.recent_request_count(
            customer.id, settings.velocity_window_seconds)
        stats = await self._customer_stats(customer)
        identity_mismatch = state.get("identity_mismatch", False)

        await tools.run_tool(self.deps, run, tools.CHECK_FRAUD_STATUS,
                             {"customer_id": customer.customer_id},
                             lambda: tools.check_fraud_status(customer))
        await tools.run_tool(self.deps, run, tools.COMPUTE_TRUST_KARMA_SCORE,
                             {"customer_id": customer.customer_id},
                             lambda: tools.compute_trust_karma_score(customer, stats, settings))
        await tools.run_tool(self.deps, run, tools.PREDICT_FRAUD_RISK,
                             {"order_id": order.order_id, "velocity": velocity_count},
                             lambda: tools.predict_fraud_risk(customer, order, stats,
                                                              velocity_count, settings))
        await tools.run_tool(self.deps, run, tools.DETECT_FRAUD_PATTERNS,
                             {"order_id": order.order_id},
                             lambda: tools.detect_fraud_patterns(customer, order, stats,
                                                                 velocity_count,
                                                                 identity_mismatch, settings))

        profile = assess(customer, order, stats, velocity_count, identity_mismatch, settings)
        await self.deps.trace.set_risk(run, profile.to_assessment(run.id))
        await self.deps.emit("risk", {
            "karma_score": profile.karma_score, "karma_band": profile.karma_band.value,
            "fraud_score": profile.fraud_score, "fraud_band": profile.fraud_band.value,
            "patterns": profile.patterns, "rationale": profile.rationale,
            "routing": profile.routing.value,
        })

        route = {
            RiskRouting.DENY_FRAUD: "decide",
            RiskRouting.REVIEW: "human_review",
            RiskRouting.CONTINUE: "policy_tools",
        }[profile.routing]
        return {
            "risk_profile": profile,
            "review_reason": (f"Fraud signals require review: {profile.rationale}"
                              if profile.routing == RiskRouting.REVIEW
                              else state.get("review_reason", "")),
            "route": route,
        }

    async def _customer_stats(self, customer: Customer) -> dict:
        from app.crm.service import customer_stats
        return await customer_stats(self.deps.store, customer)

    # ------------------------------------------------------------------ policy
    async def policy_tools(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "policy_tools"})
        run = await self._run(state)
        customer = state["customer"]
        order = state["order"]
        settings = self.deps.settings
        now = utcnow()

        await tools.run_tool(self.deps, run, tools.CHECK_REFUND_WINDOW,
                             {"order_id": order.order_id},
                             lambda: tools.check_refund_window(order, now,
                                                               settings.refund_window_days))
        await tools.run_tool(self.deps, run, tools.VALIDATE_REFUND_HISTORY,
                             {"customer_id": customer.customer_id},
                             lambda: tools.validate_refund_history(
                                 self.deps.store, customer, now, settings.max_refunds,
                                 settings.refund_window_months))

        data = await policy_engine.build_policy_input(self.deps.store, customer, order)
        result = policy_engine.evaluate(data, settings)
        await tools.run_tool(self.deps, run, tools.POLICY_EVALUATION,
                             {"order_id": order.order_id}, lambda: result.as_dict())

        await self.deps.trace.set_policy(run, PolicyEvaluation(
            run_id=run.id, passed=result.passed,
            rule_results=[r.as_dict() for r in result.rule_results],
            failed_rules=result.failed_rules))
        await self.deps.emit("policy", {
            "passed": result.passed, "failed_rules": result.failed_rules,
            "soft_flags": result.soft_flags,
            "rule_results": [r.as_dict() for r in result.rule_results],
        })
        return {"policy_result": result, "route": "reason"}

    # ------------------------------------------------------------------ reason
    async def reason(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "reason"})
        run = await self._run(state)
        ctx = self._reason_context(state)
        summary = ""
        try:
            summary = await self.deps.llm.chat(
                messages=[
                    {"role": "system", "content": prompts.SYSTEM_PROMPT},
                    {"role": "user", "content": prompts.REASON_PROMPT + "\n\nContext:\n" + ctx},
                ],
                max_tokens=120,
            )
        except Exception as exc:  # noqa: BLE001 - summary is best-effort
            await self.deps.trace.add_error(run, "llm", f"reason summary failed: {exc}",
                                            retryable=True)
        summary = (summary or "Decision computed from policy, fraud and identity checks.").strip()
        run.thought_summary = summary
        await self.deps.store.update_run(run)
        await self.deps.emit("thought", {"summary": summary})
        return {"thought_summary": summary, "route": "decide"}

    def _reason_context(self, state: AgentState) -> str:
        pr = state.get("policy_result")
        rp = state.get("risk_profile")
        parts = [
            f"identity_verified={state.get('identity_verified')}",
            f"policy_passed={getattr(pr, 'passed', None)}",
            f"failed_rules={getattr(pr, 'failed_rules', [])}",
        ]
        if rp is not None:
            parts.append(f"karma_band={rp.karma_band.value}")
            parts.append(f"fraud_band={rp.fraud_band.value}")
            parts.append(f"patterns={rp.patterns}")
        return ", ".join(parts)

    # ------------------------------------------------------------------ decide
    async def decide(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "decide"})
        run = await self._run(state)
        customer = state["customer"]
        order = state["order"]
        profile = state.get("risk_profile")
        policy_result = state.get("policy_result")

        # Replay / idempotency: return the prior decision for this order, never re-process.
        prior = await idempotency.existing_decision(self.deps.store, order.order_id)
        if prior is not None:
            await self.deps.emit("decision", {
                "outcome": prior.outcome.value,
                "amount": float(prior.amount) if prior.amount is not None else None,
                "reason": prior.reason_summary, "replay": True})
            await self.deps.trace.set_decision(run, prior)
            await self.deps.trace.finish(run, RunStatus.COMPLETED,
                                         confidence=state.get("confidence"))
            return {"decision": _gate_like(prior), "outcome_kind": "decision",
                    "route": "respond"}

        # Build the gate context. If we arrived via fraud-deny we may not have a policy result.
        if policy_result is None:
            data = await policy_engine.build_policy_input(self.deps.store, customer, order)
            policy_result = policy_engine.evaluate(data, self.deps.settings)
        routing = profile.routing if profile is not None else RiskRouting.REVIEW
        rationale = profile.rationale if profile is not None else "No risk profile available."

        ctx = GateContext(
            identity_verified=state.get("identity_verified", False),
            policy_result=policy_result, risk_routing=routing,
            risk_rationale=rationale, order=order)
        gate = await tools.run_tool(
            self.deps, run, tools.GENERATE_FINAL_DECISION, {"order_id": order.order_id},
            lambda: tools.generate_final_decision(ctx))

        if gate.route == "review":
            return {"decision": gate, "review_reason": gate.reason_summary,
                    "outcome_kind": "review", "route": "human_review"}

        # Approve or deny → persist an immutable decision record.
        amount = gate.amount
        if gate.route == "approve":
            await self.deps.store.mark_order_refunded(order.order_id)
            await self.deps.store.add_refund_record(RefundRecord(
                customer_id=customer.id, order_id=order.order_id,
                amount=amount, reason="approved refund"))

        decision = RefundDecision(
            run_id=run.id, outcome=gate.outcome, amount=amount,
            reason_summary=gate.reason_summary, customer_reply=gate.reason_summary,
            idempotency_key=gate.idempotency_key, processed=(gate.route == "approve"),
            decided_by="engine")
        await self.deps.trace.set_decision(run, decision)
        await self.deps.trace.audit(actor="engine", event="DECISION_FINALIZED", payload={
            "outcome": gate.outcome.value,
            "amount": float(amount) if amount is not None else None,
            "order_id": order.order_id, "idempotency_key": gate.idempotency_key,
        }, run_id=run.id)
        await self.deps.emit("decision", {
            "outcome": gate.outcome.value,
            "amount": float(amount) if amount is not None else None,
            "reason": gate.reason_summary, "failed_gates": gate.failed_gates})
        await self.deps.trace.finish(run, RunStatus.COMPLETED, confidence=state.get("confidence"))
        return {"decision": gate, "outcome_kind": "decision", "route": "respond"}

    # ------------------------------------------------------------------ human review
    async def human_review(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "human_review"})
        run = await self._run(state)
        reason = state.get("review_reason") or "Case requires human review."
        await self.deps.trace.create_review(run, reason)
        await self.deps.trace.audit(actor="engine", event="REVIEW_QUEUED",
                                    payload={"reason": reason}, run_id=run.id)
        await self.deps.trace.finish(run, RunStatus.ESCALATED, confidence=state.get("confidence"))
        await self.deps.emit("review", {"reason": reason})
        return {"outcome_kind": "review", "route": "respond"}

    # ------------------------------------------------------------------ respond
    async def respond(self, state: AgentState) -> dict:
        await self.deps.emit("status", {"node": "respond"})
        run = await self._run(state)
        ctx = self._reply_context(state)
        reply = ""
        try:
            reply = await self.deps.llm.chat(
                messages=[
                    {"role": "system", "content": prompts.SYSTEM_PROMPT},
                    {"role": "user", "content": prompts.REPLY_PROMPT + "\n\nResult:\n" + ctx},
                ],
                max_tokens=200,
            )
        except Exception as exc:  # noqa: BLE001 - fall back to a templated reply
            await self.deps.trace.add_error(run, "llm", f"reply drafting failed: {exc}",
                                            retryable=True)
        reply = _sanitize_out(reply) or self._fallback_reply(state)

        await self.deps.store.add_message(Message(
            conversation_id=state["conversation_id"], role="assistant", content=reply))

        # Keep the stored decision's customer_reply in sync with what we actually said.
        if run.decision is not None:
            run.decision.customer_reply = reply
            await self.deps.store.set_decision(run.decision)

        if run.status == RunStatus.RUNNING:
            await self.deps.trace.finish(run, RunStatus.COMPLETED,
                                         confidence=state.get("confidence"))

        conv = await self.deps.store.get_conversation(state["conversation_id"])
        if conv:
            conv.status = run.status
            await self.deps.store.update_conversation(conv)

        await self.deps.emit("message", {"content": reply})
        await self.deps.emit("done", {"status": run.status.value})
        return {"customer_reply": reply}

    def _reply_context(self, state: AgentState) -> str:
        kind = state.get("outcome_kind")
        if kind == "decision" and state.get("decision") is not None:
            d = state["decision"]
            amt = f"{d.amount}" if d.amount is not None else "N/A"
            return (f"OUTCOME={d.outcome.value}; AMOUNT={amt}; "
                    f"REASON={d.reason_summary}")
        if kind == "review":
            return f"OUTCOME=ESCALATED_TO_HUMAN_REVIEW; REASON={state.get('review_reason', '')}"
        if kind == "not_found":
            return ("OUTCOME=NOT_FOUND; Do not confirm whether any account/order exists; "
                    "ask the customer to re-check their order id and email.")
        if kind == "clarify":
            return f"OUTCOME=NEED_MORE_INFO; MISSING={state.get('clarify_need', 'order details')}"
        return "OUTCOME=UNKNOWN; ask the customer to restate their request."

    def _fallback_reply(self, state: AgentState) -> str:
        kind = state.get("outcome_kind")
        if kind == "decision" and state.get("decision") is not None:
            return state["decision"].reason_summary
        if kind == "review":
            return ("Thanks for your patience — a specialist is reviewing your refund request "
                    "and you'll hear back shortly.")
        if kind == "not_found":
            return ("I couldn't match those details. Please double-check your order id and the "
                    "email used on the order, and try again.")
        if kind == "clarify":
            return f"To look into your refund, could you share {state.get('clarify_need', 'your order details')}?"
        return "Could you please restate your refund request with your order id and email?"


# --------------------------------------------------------------------------- helpers
_OUT_DELIMS = re.compile(r"<<<.*?>>>", re.S)


def _sanitize_out(text: str) -> str:
    text = _OUT_DELIMS.sub("", text or "")
    return text.strip()


def _gate_like(decision: RefundDecision):
    """Adapt a persisted RefundDecision to the small shape the reply context reads."""
    from app.security.decision_gate import GateDecision
    return GateDecision(
        outcome=decision.outcome, amount=decision.amount,
        reason_summary=decision.reason_summary, idempotency_key=decision.idempotency_key,
        route=decision.outcome.value.lower())
