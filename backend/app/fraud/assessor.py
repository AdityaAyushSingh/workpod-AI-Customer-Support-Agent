"""Fraud assessor — combines karma + fraud-risk + patterns into a single RiskProfile and a
routing decision.

Routing (matches the policy doc):
  • FRAUD_FLAGGED / BLOCKED karma / (HIGH band + a high-severity pattern) → DENY_FRAUD
  • MEDIUM (or HIGH without a strong pattern), or any uncertainty                → REVIEW
  • LOW band                                                                     → CONTINUE

HIGH-severity patterns and a RISKY karma band each *escalate* the fraud band by one level —
this is what turns a quiet "serial refunder" into a HIGH-risk DENY.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from app.config import Settings, get_settings
from app.data.models import (
    AccountStatus,
    Customer,
    FraudRiskBand,
    KarmaBand,
    Order,
    RiskAssessment,
)
from app.data.repository import DataStore
from app.fraud import karma as karma_mod
from app.fraud import patterns as patterns_mod
from app.fraud import risk as risk_mod

_BANDS = [FraudRiskBand.LOW, FraudRiskBand.MEDIUM, FraudRiskBand.HIGH]


class RiskRouting(str, Enum):
    DENY_FRAUD = "DENY_FRAUD"
    REVIEW = "REVIEW"
    CONTINUE = "CONTINUE"


def _escalate(band: FraudRiskBand, steps: int) -> FraudRiskBand:
    idx = min(len(_BANDS) - 1, _BANDS.index(band) + max(0, steps))
    return _BANDS[idx]


@dataclass
class RiskProfile:
    karma_score: float
    karma_band: KarmaBand
    fraud_score: float
    base_fraud_band: FraudRiskBand
    fraud_band: FraudRiskBand  # effective band after escalation
    patterns: list[str]
    pattern_details: list[dict]
    features: dict
    karma_breakdown: dict
    routing: RiskRouting
    rationale: str = field(default="")

    def to_assessment(self, run_id: str) -> RiskAssessment:
        return RiskAssessment(
            run_id=run_id,
            karma_score=self.karma_score,
            karma_band=self.karma_band,
            fraud_score=self.fraud_score,
            fraud_band=self.fraud_band,
            features={**self.features, "karma_breakdown": self.karma_breakdown,
                      "base_fraud_band": self.base_fraud_band.value},
            patterns=self.patterns,
            rationale=self.rationale,
        )


def assess(
    customer: Customer,
    order: Order,
    stats: dict,
    velocity_count: int = 0,
    identity_mismatch: bool = False,
    settings: Settings | None = None,
) -> RiskProfile:
    settings = settings or get_settings()

    karma_score, karma_band, karma_breakdown = karma_mod.compute_karma(customer, stats, settings)
    fraud_score, base_band, features = risk_mod.compute_fraud_risk(
        customer, order, stats, velocity_count, settings)
    matches = patterns_mod.detect_patterns(
        customer, order, stats, velocity_count, identity_mismatch, settings)

    high_patterns = patterns_mod.has_high_severity(matches)
    bumps = sum(1 for m in matches if m.severity == patterns_mod.HIGH)
    if karma_band == KarmaBand.RISKY:
        bumps += 1
    effective_band = _escalate(base_band, bumps)

    hard_block = (
        customer.account_status == AccountStatus.FRAUD_FLAGGED
        or karma_band == KarmaBand.BLOCKED
    )

    if hard_block or (effective_band == FraudRiskBand.HIGH and high_patterns):
        routing = RiskRouting.DENY_FRAUD
        if hard_block:
            effective_band = FraudRiskBand.HIGH
    elif effective_band in (FraudRiskBand.MEDIUM, FraudRiskBand.HIGH):
        routing = RiskRouting.REVIEW
    else:
        routing = RiskRouting.CONTINUE

    pattern_names = [m.pattern for m in matches]
    rationale = _rationale(routing, karma_band, effective_band, matches)

    return RiskProfile(
        karma_score=karma_score,
        karma_band=karma_band,
        fraud_score=fraud_score,
        base_fraud_band=base_band,
        fraud_band=effective_band,
        patterns=pattern_names,
        pattern_details=[m.as_dict() for m in matches],
        features=features,
        karma_breakdown=karma_breakdown,
        routing=routing,
        rationale=rationale,
    )


def _rationale(routing: RiskRouting, karma_band: KarmaBand, band: FraudRiskBand,
               matches: list[patterns_mod.PatternMatch]) -> str:
    flags = ", ".join(m.pattern for m in matches) or "none"
    if routing == RiskRouting.DENY_FRAUD:
        return (f"Denied on fraud grounds: karma {karma_band.value}, fraud band "
                f"{band.value}, flags [{flags}].")
    if routing == RiskRouting.REVIEW:
        return (f"Routed to human review: karma {karma_band.value}, fraud band "
                f"{band.value}, flags [{flags}].")
    return f"Risk acceptable: karma {karma_band.value}, fraud band {band.value}, flags [{flags}]."


async def assess_with_store(
    store: DataStore,
    customer: Customer,
    order: Order,
    identity_mismatch: bool = False,
    settings: Settings | None = None,
) -> RiskProfile:
    """Fetch history + runtime velocity from the store, then assess."""
    from app.crm.service import customer_stats

    settings = settings or get_settings()
    stats = await customer_stats(store, customer)
    velocity_count = await store.recent_request_count(customer.id, settings.velocity_window_seconds)
    return assess(customer, order, stats, velocity_count, identity_mismatch, settings)
