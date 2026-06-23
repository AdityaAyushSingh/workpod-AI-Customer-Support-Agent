"""StateGraph wiring.

Builds the refund workflow from the nodes in `nodes.py`. Branching is driven by the
`route` value each node sets; the conditional edges below map those values to the next node.
The graph is compiled fresh per request with request-scoped dependencies (store, llm, trace,
and the SSE emitter) injected via `AgentDeps`.

Tool-running nodes are wrapped by `_safe`: any unhandled exception is logged as an ErrorLog
and routes to human review (fail closed — never an auto-deny or a silent approval).
"""

from __future__ import annotations

import structlog
from langgraph.graph import END, START, StateGraph

from app.agent.nodes import RefundAgent
from app.agent.state import AgentDeps, AgentState

log = structlog.get_logger("agent")


def _route(state: AgentState) -> str:
    return state.get("route", "respond")


def _safe(deps: AgentDeps, fn):
    async def wrapped(state: AgentState) -> dict:
        try:
            return await fn(state)
        except Exception as exc:  # noqa: BLE001 - fail closed to human review
            log.error("node_failed", node=fn.__name__, error=str(exc))
            run = await deps.store.get_run(state["run_id"])
            if run is not None:
                await deps.trace.add_error(run, "tool", f"{fn.__name__} failed: {exc}",
                                           retryable=True)
            await deps.emit("error", {"message": "A verification step failed; "
                                                 "routing your request to human review."})
            return {"route": "human_review", "outcome_kind": "review",
                    "review_reason": f"A verification step failed ({fn.__name__}); "
                                     "routed to human review."}

    wrapped.__name__ = fn.__name__
    return wrapped


def build_graph(deps: AgentDeps):
    agent = RefundAgent(deps)
    g: StateGraph = StateGraph(AgentState)

    # Light nodes handle their own errors internally.
    g.add_node("injection_guard", agent.injection_guard)
    g.add_node("identify", agent.identify)
    g.add_node("reason", agent.reason)
    g.add_node("human_review", agent.human_review)
    g.add_node("respond", agent.respond)
    # Tool-running nodes fail closed via _safe.
    g.add_node("lookup", _safe(deps, agent.lookup))
    g.add_node("verify_identity", _safe(deps, agent.verify_identity))
    g.add_node("risk_assessment", _safe(deps, agent.risk_assessment))
    g.add_node("policy_tools", _safe(deps, agent.policy_tools))
    g.add_node("decide", _safe(deps, agent.decide))

    g.add_edge(START, "injection_guard")
    g.add_conditional_edges("injection_guard", _route,
                            {"identify": "identify", "human_review": "human_review"})
    g.add_conditional_edges("identify", _route,
                            {"lookup": "lookup", "clarify": "respond",
                             "human_review": "human_review"})
    g.add_conditional_edges("lookup", _route,
                            {"verify_identity": "verify_identity",
                             "human_review": "human_review",
                             "not_found": "respond", "clarify": "respond"})
    g.add_conditional_edges("verify_identity", _route,
                            {"risk_assessment": "risk_assessment", "decide": "decide",
                             "human_review": "human_review", "clarify": "respond"})
    g.add_conditional_edges("risk_assessment", _route,
                            {"policy_tools": "policy_tools",
                             "human_review": "human_review", "decide": "decide"})
    g.add_conditional_edges("policy_tools", _route,
                            {"reason": "reason", "human_review": "human_review"})
    g.add_edge("reason", "decide")
    g.add_conditional_edges("decide", _route,
                            {"respond": "respond", "human_review": "human_review"})
    g.add_edge("human_review", "respond")
    g.add_edge("respond", END)

    return g.compile()
