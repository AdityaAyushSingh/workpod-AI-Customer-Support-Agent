"""Trace service — the single place that persists a run's reasoning trace.

Every node writes through here so the admin dashboard can reconstruct exactly what happened:
the run root, each tool execution (with timing + attempts), the risk assessment, the policy
evaluation, the decision, any errors, and an immutable audit entry on finalisation.
"""

from __future__ import annotations

from typing import Any

from app.data.models import (
    AgentRun,
    ErrorLog,
    PolicyEvaluation,
    RefundDecision,
    ReviewCase,
    ReviewStatus,
    RiskAssessment,
    RunStatus,
    ToolExecution,
    utcnow,
)
from app.data.repository import DataStore
from app.security import audit


class TraceService:
    def __init__(self, store: DataStore) -> None:
        self.store = store

    async def start_run(self, conversation_id: str, user_message: str) -> AgentRun:
        run = AgentRun(conversation_id=conversation_id, user_message=user_message)
        return await self.store.create_run(run)

    async def record_tool(self, run: AgentRun, tool: ToolExecution) -> ToolExecution:
        run.tools.append(tool)
        await self.store.add_tool_execution(tool)
        await self.store.update_run(run)
        return tool

    async def set_policy(self, run: AgentRun, evaluation: PolicyEvaluation) -> PolicyEvaluation:
        run.policy = evaluation
        await self.store.set_policy_evaluation(evaluation)
        await self.store.update_run(run)
        return evaluation

    async def set_risk(self, run: AgentRun, assessment: RiskAssessment) -> RiskAssessment:
        run.risk = assessment
        await self.store.set_risk_assessment(assessment)
        await self.store.update_run(run)
        return assessment

    async def set_decision(self, run: AgentRun, decision: RefundDecision) -> RefundDecision:
        run.decision = decision
        await self.store.set_decision(decision)
        await self.store.update_run(run)
        return decision

    async def create_review(self, run: AgentRun, reason: str) -> ReviewCase:
        case = ReviewCase(run_id=run.id, reason=reason, status=ReviewStatus.PENDING)
        run.review = case
        await self.store.create_review_case(case)
        await self.store.update_run(run)
        return case

    async def add_error(
        self, run: AgentRun | None, scope: str, message: str,
        detail: dict[str, Any] | None = None, retryable: bool = False,
    ) -> ErrorLog:
        err = ErrorLog(
            run_id=run.id if run else None, scope=scope, message=message,
            detail=detail, retryable=retryable,
        )
        if run is not None:
            run.errors.append(err)
            await self.store.update_run(run)
        await self.store.add_error(err)
        return err

    async def audit(self, actor: str, event: str, payload: dict, run_id: str | None = None) -> None:
        await audit.record(self.store, actor=actor, event=event, payload=payload, run_id=run_id)

    async def finish(
        self, run: AgentRun, status: RunStatus, *,
        confidence: float | None = None, thought_summary: str | None = None,
        identity_verified: bool | None = None,
    ) -> AgentRun:
        run.status = status
        if confidence is not None:
            run.confidence = confidence
        if thought_summary is not None:
            run.thought_summary = thought_summary
        if identity_verified is not None:
            run.identity_verified = identity_verified
        run.finished_at = utcnow()
        run.duration_ms = int((run.finished_at - run.started_at).total_seconds() * 1000)
        await self.store.update_run(run)
        return run
