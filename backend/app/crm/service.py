"""CRM service — customer/order lookups and derived statistics.

Thin domain layer over the `DataStore`. It also computes the customer-history features the
fraud engine consumes (refund ratio, velocity, mean order value, account age), keeping all
data aggregation in one place.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from statistics import fmean

from app.data.models import Customer, DecisionOutcome, Order, utcnow
from app.data.repository import DataStore


def mask_email(email: str) -> str:
    """Mask an email for display before identity is verified."""
    try:
        local, domain = email.split("@", 1)
    except ValueError:
        return "***"
    head = local[0] if local else "*"
    return f"{head}***@{domain}"


async def lookup_customer(
    store: DataStore,
    *,
    customer_id: str | None = None,
    email: str | None = None,
    name: str | None = None,
) -> tuple[list[Customer], str]:
    """Resolve a customer by the strongest identifier available.

    Returns (matches, match_kind). `match_kind` is one of customer_id | email | name | none.
    Name matching can legitimately return multiple customers (→ disambiguation / review).
    """
    if customer_id:
        c = await store.get_customer_by_customer_id(customer_id)
        if c:
            return [c], "customer_id"
    if email:
        matches = await store.find_customers_by_email(email)
        if matches:
            return matches, "email"
    if name:
        matches = await store.find_customers_by_name(name)
        if matches:
            return matches, "name"
    return [], "none"


async def get_order_for_customer(
    store: DataStore, customer: Customer, order_id: str
) -> Order | None:
    order = await store.get_order(order_id)
    if order and order.customer_id == customer.id:
        return order
    return None


async def _recent_denied_count(store: DataStore, customer: Customer) -> int:
    """How many of this customer's recent runs ended in DENIED."""
    convs = {c.id for c in await store.list_conversations() if c.customer_id == customer.id}
    if not convs:
        return 0
    count = 0
    for run in await store.list_runs():
        if run.conversation_id in convs and run.decision and \
                run.decision.outcome == DecisionOutcome.DENIED:
            count += 1
    return count


async def customer_stats(store: DataStore, customer: Customer) -> dict:
    """Aggregate the customer-history features used by karma + fraud scoring."""
    orders = await store.list_orders_for_customer(customer.id)
    refunds = await store.list_refunds_for_customer(customer.id)

    six_months_ago = utcnow() - timedelta(days=180)
    refunds_6mo = [r for r in refunds if r.created_at >= six_months_ago]

    order_values = [float(o.order_value) for o in orders]
    mean_value = fmean(order_values) if order_values else 0.0
    account_age_days = max((utcnow() - customer.signup_date).days, 0)

    return {
        "lifetime_orders": len(orders),
        "lifetime_refunds": len(refunds),
        "refund_ratio": round(len(refunds) / max(len(orders), 1), 3),
        "refunds_6mo": len(refunds_6mo),
        "mean_order_value": round(mean_value, 2),
        "account_age_days": account_age_days,
        "recent_denied": await _recent_denied_count(store, customer),
    }


def order_value_decimal(order: Order) -> Decimal:
    return order.order_value
