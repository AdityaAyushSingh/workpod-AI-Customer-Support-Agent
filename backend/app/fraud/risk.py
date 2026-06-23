"""Fraud-risk predictor.

Scores the *current refund query* against the customer's existing data using a small set of
normalised, weighted features. Deterministic and explainable — every feature value and the
weighted contribution are returned so the admin dashboard can show *why* a score is what it
is. The score in [0,1] maps to LOW / MEDIUM / HIGH bands.
"""

from __future__ import annotations

from app.config import Settings, get_settings
from app.data.models import AccountStatus, Customer, CustomerTier, FraudRiskBand, Order

# Feature weights (sum = 1.0).
WEIGHTS = {
    "refund_ratio": 0.20,
    "velocity": 0.20,
    "value_anomaly": 0.20,
    "account_age": 0.10,
    "recent_denied": 0.10,
    "tier": 0.10,
    "account_status": 0.10,
}

_TIER_RISK = {
    CustomerTier.PLATINUM: 0.0,
    CustomerTier.GOLD: 0.1,
    CustomerTier.SILVER: 0.25,
    CustomerTier.STANDARD: 0.4,
}


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def mean_other_orders(stats: dict, order: Order) -> float:
    """Mean value of the customer's *other* orders (excludes the one in question)."""
    n = stats["lifetime_orders"]
    if n <= 1:
        return 0.0
    total = stats["mean_order_value"] * n
    return max(0.0, (total - float(order.order_value)) / (n - 1))


def _band(score: float, settings: Settings) -> FraudRiskBand:
    if score < settings.fraud_low_ceiling:
        return FraudRiskBand.LOW
    if score > settings.fraud_high_floor:
        return FraudRiskBand.HIGH
    return FraudRiskBand.MEDIUM


def compute_fraud_risk(
    customer: Customer,
    order: Order,
    stats: dict,
    velocity_count: int = 0,
    settings: Settings | None = None,
) -> tuple[float, FraudRiskBand, dict]:
    settings = settings or get_settings()

    # --- normalised features in [0,1] ---
    refund_ratio_n = _clamp(stats["refund_ratio"] / 2.0)  # ratio 2.0 → 1.0
    velocity_n = _clamp(max(stats["refunds_6mo"] / 3.0,
                            velocity_count / max(settings.velocity_spike_count, 1)))

    mean_other = mean_other_orders(stats, order)
    if mean_other > 0:
        ratio = float(order.order_value) / mean_other
        value_anomaly_n = _clamp((ratio - 1.0) / 9.0)  # 10x → 1.0
    else:
        value_anomaly_n = 0.0

    account_age_n = _clamp((180 - stats["account_age_days"]) / 180.0)
    recent_denied_n = _clamp(stats["recent_denied"] / 3.0)
    tier_n = _TIER_RISK.get(customer.tier, 0.4)
    status_n = {
        AccountStatus.FRAUD_FLAGGED: 1.0,
        AccountStatus.SUSPENDED: 0.6,
        AccountStatus.CLOSED: 0.8,
    }.get(customer.account_status, 0.0)

    features = {
        "refund_ratio": round(refund_ratio_n, 3),
        "velocity": round(velocity_n, 3),
        "value_anomaly": round(value_anomaly_n, 3),
        "account_age": round(account_age_n, 3),
        "recent_denied": round(recent_denied_n, 3),
        "tier": round(tier_n, 3),
        "account_status": round(status_n, 3),
    }

    score = round(sum(WEIGHTS[k] * v for k, v in features.items()), 3)
    band = _band(score, settings)

    # Echo back raw context for the dashboard.
    features_with_context = {
        **features,
        "_raw": {
            "refund_ratio": stats["refund_ratio"],
            "refunds_6mo": stats["refunds_6mo"],
            "velocity_count": velocity_count,
            "mean_other_orders": round(mean_other, 2),
            "order_value": float(order.order_value),
            "account_age_days": stats["account_age_days"],
        },
    }
    return score, band, features_with_context
