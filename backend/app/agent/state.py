"""Agent state (LangGraph) + the dependency container passed to nodes.

`AgentState` is the typed bag of values that flows between nodes. Only `errors` accumulates
(via a reducer); everything else is overwritten by the node that owns it. Domain objects
(Customer, Order, PolicyResult, RiskProfile, GateDecision) are carried as-is.

`AgentDeps` bundles the collaborators a node needs — store, llm, settings, trace, and the
SSE `emit` callback — so nodes stay pure-ish and fully testable with fakes.
"""

from __future__ import annotations

import operator
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Any, TypedDict

from app.config import Settings
from app.data.models import Customer, Order
from app.data.repository import DataStore
from app.fraud.assessor import RiskProfile
from app.llm.base import LLMProvider
from app.policy.engine import PolicyResult
from app.security.decision_gate import GateDecision
from app.services.trace import TraceService

EmitFn = Callable[[str, dict[str, Any]], Awaitable[None]]


class AgentState(TypedDict, total=False):
    run_id: str
    conversation_id: str

    raw_query: str
    sanitized_query: str
    injection_flags: list[dict]
    client_hints: dict[str, Any]

    extracted: dict[str, Any]
    confidence: float

    customer: Customer | None
    candidates: list[Customer]
    order: Order | None

    identity_verified: bool
    identity_result: dict[str, Any]
    identity_mismatch: bool

    risk_profile: RiskProfile | None
    policy_result: PolicyResult | None

    decision: GateDecision | None
    review_reason: str
    outcome_kind: str  # decision | review | not_found | clarify
    clarify_need: str
    customer_reply: str
    thought_summary: str

    route: str  # transient: branch hint read by the next conditional edge
    errors: Annotated[list[dict], operator.add]


@dataclass
class AgentDeps:
    store: DataStore
    llm: LLMProvider
    settings: Settings
    trace: TraceService
    emit: EmitFn
