"""Executable refund-policy rules.

Each rule is a **pure function** returning a `RuleResult`. They contain no LLM calls and no
I/O, which is exactly why they are trustworthy and unit-testable at every boundary. The
agent's decision is computed from these results — never from model free-text.

`hard=True`  → a failure is a hard DENY reason.
`hard=False` → a failure is a soft signal (e.g. high value) that routes to human review.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.data.models import AccountStatus, Customer, DeliveryStatus, Order, ProductType


@dataclass(frozen=True)
class RuleResult:
    rule: str
    passed: bool
    detail: str
    hard: bool = True

    def as_dict(self) -> dict:
        return {"rule": self.rule, "passed": self.passed, "detail": self.detail, "hard": self.hard}


def within_refund_window(order: Order, now: datetime, days: int = 30) -> RuleResult:
    age_days = (now - order.purchase_date).days
    ok = age_days <= days
    return RuleResult(
        "refund_window",
        ok,
        f"Order is {age_days} day(s) old; limit is {days} days."
        if ok else f"Refund window expired: {age_days} days old > {days}-day limit.",
    )


def digital_not_downloaded(order: Order) -> RuleResult:
    is_digital = order.product_type == ProductType.DIGITAL
    violated = is_digital and order.digital_downloaded
    ok = not violated
    if not is_digital:
        detail = "Physical product — download rule N/A."
    elif ok:
        detail = "Digital product not yet downloaded."
    else:
        detail = "Digital product already downloaded — not refundable."
    return RuleResult("digital_download", ok, detail)


def under_refund_limit(refunds_in_window: int, now: datetime, max_refunds: int = 2,
                       months: int = 6) -> RuleResult:
    ok = refunds_in_window < max_refunds
    return RuleResult(
        "refund_limit",
        ok,
        f"{refunds_in_window} refund(s) in last {months} months; limit is {max_refunds}."
        if ok else
        f"Refund limit reached: {refunds_in_window} refund(s) in last {months} months "
        f"(max {max_refunds}).",
    )


def order_is_delivered(order: Order) -> RuleResult:
    ok = order.delivery_status == DeliveryStatus.DELIVERED
    return RuleResult(
        "delivered",
        ok,
        "Order delivered." if ok
        else f"Order not delivered (status: {order.delivery_status.value}).",
    )


def account_not_fraud(customer: Customer) -> RuleResult:
    ok = customer.account_status != AccountStatus.FRAUD_FLAGGED
    return RuleResult(
        "account_status",
        ok,
        "Account in good standing." if ok else "Account is fraud-flagged.",
    )


def order_not_already_refunded(order: Order) -> RuleResult:
    ok = not order.refunded
    return RuleResult(
        "not_already_refunded",
        ok,
        "Order has not been refunded." if ok else "Order has already been refunded.",
    )


def order_value_within_threshold(order: Order, threshold: Decimal | float = 500) -> RuleResult:
    """Soft rule: very high-value orders are routed to human review, not denied."""
    threshold = Decimal(str(threshold))
    ok = order.order_value <= threshold
    return RuleResult(
        "high_value",
        ok,
        f"Order value {order.order_value} within auto-approve threshold {threshold}."
        if ok else
        f"High-value order ({order.order_value} > {threshold}) — needs human review.",
        hard=False,
    )
