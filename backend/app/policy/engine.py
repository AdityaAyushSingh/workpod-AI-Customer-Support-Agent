"""Policy engine — orchestrates the executable rules into a single `PolicyResult`.

`build_policy_input` gathers the data each rule needs (pre-fetched, so rules stay pure).
`evaluate` runs every rule and aggregates: `passed` is true only when **all hard rules**
pass; soft-rule failures surface as `soft_flags` (e.g. high value → review).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.config import Settings, get_settings
from app.crm.service import customer_stats
from app.data.models import Customer, Order, utcnow
from app.data.repository import DataStore
from app.policy import rules
from app.policy.rules import RuleResult


@dataclass
class PolicyInput:
    customer: Customer
    order: Order
    refunds_in_window: int
    now: datetime = field(default_factory=utcnow)


@dataclass
class PolicyResult:
    passed: bool
    rule_results: list[RuleResult]
    failed_rules: list[str]
    soft_flags: list[str]

    def as_dict(self) -> dict:
        return {
            "passed": self.passed,
            "rule_results": [r.as_dict() for r in self.rule_results],
            "failed_rules": self.failed_rules,
            "soft_flags": self.soft_flags,
        }


async def build_policy_input(store: DataStore, customer: Customer, order: Order) -> PolicyInput:
    settings = get_settings()
    window_start = utcnow() - timedelta(days=settings.refund_window_months * 30)
    refunds = await store.list_refunds_for_customer(customer.id)
    refunds_in_window = sum(1 for r in refunds if r.created_at >= window_start)
    return PolicyInput(customer=customer, order=order, refunds_in_window=refunds_in_window)


def evaluate(data: PolicyInput, settings: Settings | None = None) -> PolicyResult:
    settings = settings or get_settings()
    results = [
        rules.account_not_fraud(data.customer),
        rules.order_is_delivered(data.order),
        rules.within_refund_window(data.order, data.now, settings.refund_window_days),
        rules.digital_not_downloaded(data.order),
        rules.under_refund_limit(data.refunds_in_window, data.now,
                                 settings.max_refunds, settings.refund_window_months),
        rules.order_not_already_refunded(data.order),
        rules.order_value_within_threshold(data.order, settings.high_value_threshold),
    ]
    failed_rules = [r.rule for r in results if not r.passed and r.hard]
    soft_flags = [r.rule for r in results if not r.passed and not r.hard]
    return PolicyResult(
        passed=len(failed_rules) == 0,
        rule_results=results,
        failed_rules=failed_rules,
        soft_flags=soft_flags,
    )


class PolicyEngine:
    """Convenience wrapper that fetches inputs from the store and evaluates."""

    def __init__(self, store: DataStore, settings: Settings | None = None) -> None:
        self.store = store
        self.settings = settings or get_settings()

    async def evaluate(self, customer: Customer, order: Order) -> PolicyResult:
        data = await build_policy_input(self.store, customer, order)
        return evaluate(data, self.settings)

    async def stats(self, customer: Customer) -> dict:
        return await customer_stats(self.store, customer)
