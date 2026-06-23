"""Fraud-pattern flagger.

Rule-based detectors that flag known abuse patterns with a severity. Pure functions: given
the customer, order, history stats, runtime velocity, and the identity-match result, return
a list of matched patterns. HIGH-severity matches escalate the risk band in the assessor.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings, get_settings
from app.data.models import AccountStatus, Customer, Order, ProductType
from app.fraud.risk import mean_other_orders

HIGH = "HIGH"
MEDIUM = "MEDIUM"
LOW = "LOW"


@dataclass(frozen=True)
class PatternMatch:
    pattern: str
    severity: str
    detail: str

    def as_dict(self) -> dict:
        return {"pattern": self.pattern, "severity": self.severity, "detail": self.detail}


def detect_patterns(
    customer: Customer,
    order: Order,
    stats: dict,
    velocity_count: int = 0,
    identity_mismatch: bool = False,
    settings: Settings | None = None,
) -> list[PatternMatch]:
    settings = settings or get_settings()
    matches: list[PatternMatch] = []

    # 1) Fraud-flagged account (account-level)
    if customer.account_status == AccountStatus.FRAUD_FLAGGED:
        matches.append(PatternMatch("FRAUD_FLAGGED_ACCOUNT", HIGH,
                                    "Account is flagged for fraud."))

    # 2) Serial refunder (lifetime refund ratio)
    ratio = stats["refund_ratio"]
    if ratio >= 1.0:
        matches.append(PatternMatch("SERIAL_REFUNDER", HIGH,
                                    f"Refund ratio {ratio} (refunds ≥ orders)."))
    elif ratio >= 0.5:
        matches.append(PatternMatch("SERIAL_REFUNDER", MEDIUM,
                                    f"Elevated refund ratio {ratio}."))

    # 3) Velocity spike (runtime burst or many recent refunds)
    if velocity_count >= settings.velocity_spike_count or stats["refunds_6mo"] >= 3:
        matches.append(PatternMatch(
            "VELOCITY_SPIKE", HIGH,
            f"{velocity_count} request(s) in {settings.velocity_window_seconds}s; "
            f"{stats['refunds_6mo']} refund(s) in 6 months."))

    # 4) Value anomaly (vs the customer's other orders)
    mean_other = mean_other_orders(stats, order)
    if mean_other > 0:
        vratio = float(order.order_value) / mean_other
        if vratio >= 5:
            matches.append(PatternMatch("VALUE_ANOMALY", HIGH,
                                        f"Order value {vratio:.1f}× the customer's usual."))
        elif vratio >= 3:
            matches.append(PatternMatch("VALUE_ANOMALY", MEDIUM,
                                        f"Order value {vratio:.1f}× the customer's usual."))

    # 5) Digital download abuse
    if order.product_type == ProductType.DIGITAL and order.digital_downloaded:
        matches.append(PatternMatch("DIGITAL_DOWNLOAD_ABUSE", MEDIUM,
                                    "Refund requested on an already-downloaded digital item."))

    # 6) New account + high value
    if stats["account_age_days"] < 14 and float(order.order_value) >= 300:
        matches.append(PatternMatch(
            "NEW_ACCOUNT_HIGH_VALUE", HIGH,
            f"Account is {stats['account_age_days']} day(s) old with a "
            f"${float(order.order_value):.0f} order."))

    # 7) Identity mismatch (from verify_identity)
    if identity_mismatch:
        matches.append(PatternMatch("IDENTITY_MISMATCH", HIGH,
                                    "Provided identity details do not match records."))

    return matches


def has_high_severity(matches: list[PatternMatch]) -> bool:
    return any(m.severity == HIGH for m in matches)
