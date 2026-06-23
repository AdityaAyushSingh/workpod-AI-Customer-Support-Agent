"""Admin/dashboard read APIs + audit verification.

Everything here is JWT-guarded (`AdminDep`). The reasoning trace is reconstructed from the
AgentRun and its embedded sub-records (tools, risk, policy, decision, review, errors), so a
single run object renders the whole timeline.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from fastapi import APIRouter

from app.config import get_settings
from app.data.models import DecisionOutcome, FraudRiskBand, RunStatus
from app.deps import AdminDep, DbDep
from app.fraud.karma import band_for
from app.security import audit as audit_mod

router = APIRouter(prefix="/api", tags=["admin"])


def _order_id_from_key(key: str) -> str:
    return key.split(":", 1)[1] if ":" in key else key


def _decision_view(run) -> dict:
    d = run.decision
    return {
        "run_id": run.id,
        "conversation_id": run.conversation_id,
        "outcome": d.outcome.value,
        "amount": float(d.amount) if d.amount is not None else None,
        "order_id": _order_id_from_key(d.idempotency_key),
        "reason_summary": d.reason_summary,
        "decided_by": d.decided_by,
        "processed": d.processed,
        "created_at": d.created_at.isoformat(),
    }


# --------------------------------------------------------------------------- overview
@router.get("/admin/overview")
async def overview(_: str = AdminDep, store=DbDep) -> dict:
    runs = await store.list_runs()
    decisions = [r.decision for r in runs if r.decision]
    approved = sum(1 for d in decisions if d.outcome == DecisionOutcome.APPROVED)
    denied = sum(1 for d in decisions if d.outcome == DecisionOutcome.DENIED)
    escalated = sum(1 for r in runs if r.status == RunStatus.ESCALATED)
    durations = [r.duration_ms for r in runs if r.duration_ms is not None]
    reviews = await store.list_review_cases()
    pending = sum(1 for c in reviews if c.status.value == "PENDING")
    errors = await store.list_errors()
    return {
        "runs": len(runs),
        "approved": approved,
        "denied": denied,
        "escalated": escalated,
        "errors": len(errors),
        "pending_reviews": pending,
        "avg_duration_ms": round(sum(durations) / len(durations)) if durations else 0,
        "recent_runs": [_run_summary(r) for r in runs[:8]],
    }


def _run_summary(run) -> dict:
    return {
        "id": run.id,
        "conversation_id": run.conversation_id,
        "user_message": run.user_message,
        "status": run.status.value,
        "outcome": run.decision.outcome.value if run.decision else None,
        "identity_verified": run.identity_verified,
        "injection_flags": run.injection_flags,
        "duration_ms": run.duration_ms,
        "started_at": run.started_at.isoformat(),
    }


# --------------------------------------------------------------------------- conversations
@router.get("/conversations")
async def conversations(_: str = AdminDep, store=DbDep) -> list[dict]:
    convs = await store.list_conversations()
    runs = await store.list_runs()
    by_conv: dict[str, list] = {}
    for r in runs:
        by_conv.setdefault(r.conversation_id, []).append(r)
    out = []
    for c in convs:
        msgs = await store.list_messages(c.id)
        customer = await store.get_customer(c.customer_id) if c.customer_id else None
        c_runs = by_conv.get(c.id, [])
        latest = c_runs[0] if c_runs else None
        out.append({
            "id": c.id,
            "status": c.status.value,
            "customer": customer.name if customer else None,
            "messages": len(msgs),
            "last_message": msgs[-1].content[:120] if msgs else None,
            "runs": len(c_runs),
            "latest_outcome": (latest.decision.outcome.value
                               if latest and latest.decision else None),
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat(),
        })
    return out


@router.get("/conversations/{conversation_id}")
async def conversation_detail(conversation_id: str, _: str = AdminDep, store=DbDep) -> dict:
    conv = await store.get_conversation(conversation_id)
    if conv is None:
        return {"error": "not_found"}
    messages = await store.list_messages(conversation_id)
    runs = [r for r in await store.list_runs() if r.conversation_id == conversation_id]
    customer = await store.get_customer(conv.customer_id) if conv.customer_id else None
    return {
        "conversation": conv.model_dump(),
        "customer": customer.model_dump() if customer else None,
        "messages": [m.model_dump() for m in messages],
        "runs": [r.model_dump() for r in runs],
    }


# --------------------------------------------------------------------------- runs / tools
@router.get("/admin/runs")
async def runs(outcome: str | None = None, status: str | None = None,
               _: str = AdminDep, store=DbDep) -> list[dict]:
    items = await store.list_runs()
    if status:
        items = [r for r in items if r.status.value == status.upper()]
    if outcome:
        items = [r for r in items if r.decision and r.decision.outcome.value == outcome.upper()]
    return [r.model_dump() for r in items]


@router.get("/admin/tool-logs")
async def tool_logs(_: str = AdminDep, store=DbDep) -> list[dict]:
    return [t.model_dump() for t in await store.list_tool_executions()]


@router.get("/admin/decisions")
async def decisions(_: str = AdminDep, store=DbDep) -> list[dict]:
    runs = await store.list_runs()
    seen: set[str] = set()
    out: list[dict] = []
    for r in runs:
        # A replayed run references the same decision object — list each decision once.
        if r.decision and r.decision.id not in seen:
            seen.add(r.decision.id)
            out.append(_decision_view(r))
    return out


@router.get("/admin/escalations")
async def escalations(_: str = AdminDep, store=DbDep) -> list[dict]:
    cases = await store.list_review_cases()
    out = []
    for case in cases:
        run = await store.get_run(case.run_id)
        out.append({
            "review": case.model_dump(),
            "run": _run_summary(run) if run else None,
        })
    return out


# --------------------------------------------------------------------------- fraud & trust
@router.get("/admin/fraud-overview")
async def fraud_overview(_: str = AdminDep, store=DbDep) -> dict:
    settings = get_settings()
    runs = await store.list_runs()
    risks = [r.risk for r in runs if r.risk]

    karma_bands = Counter(rk.karma_band.value for rk in risks)
    fraud_bands = Counter(rk.fraud_band.value for rk in risks)
    patterns = Counter(p for rk in risks for p in rk.patterns)

    recent_high = []
    for r in runs:
        if r.risk and r.risk.fraud_band == FraudRiskBand.HIGH:
            recent_high.append({
                "run_id": r.id, "conversation_id": r.conversation_id,
                "karma_score": r.risk.karma_score, "karma_band": r.risk.karma_band.value,
                "fraud_score": r.risk.fraud_score, "fraud_band": r.risk.fraud_band.value,
                "patterns": r.risk.patterns, "rationale": r.risk.rationale,
                "started_at": r.started_at.isoformat(),
            })
    customers = await store.list_customers()
    customer_karma = [
        {"customer_id": c.customer_id, "name": c.name, "tier": c.tier.value,
         "account_status": c.account_status.value, "karma_score": c.karma_score,
         "karma_band": band_for(c.karma_score, settings).value}
        for c in sorted(customers, key=lambda c: c.karma_score)
    ]
    return {
        "karma_bands": dict(karma_bands),
        "fraud_bands": dict(fraud_bands),
        "top_patterns": patterns.most_common(8),
        "recent_high_risk": recent_high[:10],
        "customer_karma": customer_karma,
        "assessments": len(risks),
    }


# --------------------------------------------------------------------------- errors / security
@router.get("/admin/errors")
async def errors(_: str = AdminDep, store=DbDep) -> list[dict]:
    return [e.model_dump() for e in await store.list_errors()]


@router.get("/admin/security")
async def security(_: str = AdminDep, store=DbDep) -> dict:
    entries = await store.list_audit()

    def of(event: str) -> list[dict]:
        return [e.model_dump() for e in entries if e.event == event]

    injection = of("INJECTION_BLOCKED")
    identity = of("IDENTITY_MISMATCH")
    logins = of("LOGIN_FAILED")
    return {
        "injection_attempts": injection[-25:],
        "identity_failures": identity[-25:],
        "login_failures": logins[-25:],
        "counts": {
            "injection_blocked": len(injection),
            "identity_mismatch": len(identity),
            "login_failed": len(logins),
            "audit_entries": len(entries),
        },
    }


# --------------------------------------------------------------------------- audit
@router.get("/admin/audit")
async def audit_list(_: str = AdminDep, store=DbDep) -> list[dict]:
    return [a.model_dump() for a in await store.list_audit()]


@router.post("/admin/audit/verify")
async def audit_verify(_: str = AdminDep, store=DbDep) -> dict:
    return await audit_mod.verify_chain(store)


# --------------------------------------------------------------------------- policy doc (public)
@router.get("/policy")
async def policy_doc() -> dict:
    path = Path(__file__).resolve().parents[1] / "policy" / "policy.md"
    text = path.read_text(encoding="utf-8") if path.exists() else "Policy document unavailable."
    return {"markdown": text}
