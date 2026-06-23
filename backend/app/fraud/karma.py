"""Trust / Karma score — a Zomato-style customer trust metric.

Deterministic, recomputed per request from the customer's profile + history. The seeded
`karma_score` is the baseline; current-request signals (refund ratio, recent denials,
tenure, account status) adjust it. Fraud-flagged accounts are forced to BLOCKED.
"""

from __future__ import annotations

from app.config import Settings, get_settings
from app.data.models import AccountStatus, Customer, CustomerTier, KarmaBand


def band_for(score: float, settings: Settings | None = None) -> KarmaBand:
    """Public helper: map a karma score to its band (used by the admin dashboard)."""
    settings = settings or get_settings()
    if score >= settings.karma_trusted_floor:
        return KarmaBand.TRUSTED
    if score >= settings.karma_neutral_floor:
        return KarmaBand.NEUTRAL
    if score >= settings.karma_risky_floor:
        return KarmaBand.RISKY
    return KarmaBand.BLOCKED


def _band(score: float, settings: Settings) -> KarmaBand:
    return band_for(score, settings)


_TIER_BONUS = {
    CustomerTier.STANDARD: 0.0,
    CustomerTier.SILVER: 3.0,
    CustomerTier.GOLD: 6.0,
    CustomerTier.PLATINUM: 10.0,
}


def compute_karma(
    customer: Customer, stats: dict, settings: Settings | None = None
) -> tuple[float, KarmaBand, dict]:
    settings = settings or get_settings()

    base = float(customer.karma_score)
    tier_bonus = _TIER_BONUS.get(customer.tier, 0.0)
    tenure_bonus = min(10.0, stats["account_age_days"] / 180.0)
    completed_orders_bonus = min(8.0, stats["lifetime_orders"] * 1.5)
    refund_penalty = stats["refund_ratio"] * 20.0
    denied_penalty = stats["recent_denied"] * 5.0

    suspended_penalty = 15.0 if customer.account_status == AccountStatus.SUSPENDED else 0.0

    score = (base + tier_bonus + tenure_bonus + completed_orders_bonus
             - refund_penalty - denied_penalty - suspended_penalty)

    # Fraud-flagged accounts are never trusted.
    if customer.account_status == AccountStatus.FRAUD_FLAGGED:
        score = min(score, 5.0)

    score = max(0.0, min(100.0, round(score, 1)))
    band = _band(score, settings)

    breakdown = {
        "base": round(base, 1),
        "tier_bonus": tier_bonus,
        "tenure_bonus": round(tenure_bonus, 1),
        "completed_orders_bonus": round(completed_orders_bonus, 1),
        "refund_penalty": round(refund_penalty, 1),
        "denied_penalty": round(denied_penalty, 1),
        "suspended_penalty": suspended_penalty,
    }
    return score, band, breakdown
