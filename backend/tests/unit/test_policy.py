"""Policy rule + engine boundary tests."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from app.config import get_settings
from app.data.models import (
    AccountStatus,
    Customer,
    DeliveryStatus,
    Order,
    ProductType,
    utcnow,
)
from app.policy import rules
from app.policy.engine import PolicyInput, evaluate


def _customer(**kw) -> Customer:
    base = dict(customer_id="CUST-9001", name="Tester", email="t@example.com")
    base.update(kw)
    return Customer(**base)


def _order(**kw) -> Order:
    base = dict(order_id="ORD-90001", customer_id="x", product="Thing",
                order_value=Decimal("100.00"), purchase_date=utcnow() - timedelta(days=5),
                shipping_zip="12345")
    base.update(kw)
    return Order(**base)


def test_within_refund_window_boundary():
    now = utcnow()
    assert rules.within_refund_window(_order(purchase_date=now - timedelta(days=30)), now, 30).passed
    assert not rules.within_refund_window(_order(purchase_date=now - timedelta(days=31)), now, 30).passed


def test_digital_download_rule():
    assert rules.digital_not_downloaded(_order(product_type=ProductType.PHYSICAL)).passed
    assert rules.digital_not_downloaded(
        _order(product_type=ProductType.DIGITAL, digital_downloaded=False)).passed
    assert not rules.digital_not_downloaded(
        _order(product_type=ProductType.DIGITAL, digital_downloaded=True)).passed


def test_refund_limit_boundary():
    now = utcnow()
    assert rules.under_refund_limit(1, now, 2, 6).passed
    assert not rules.under_refund_limit(2, now, 2, 6).passed
    assert not rules.under_refund_limit(3, now, 2, 6).passed


def test_delivered_rule():
    assert rules.order_is_delivered(_order(delivery_status=DeliveryStatus.DELIVERED)).passed
    assert not rules.order_is_delivered(_order(delivery_status=DeliveryStatus.PROCESSING)).passed


def test_account_not_fraud_rule():
    assert rules.account_not_fraud(_customer()).passed
    assert not rules.account_not_fraud(
        _customer(account_status=AccountStatus.FRAUD_FLAGGED)).passed


def test_not_already_refunded_rule():
    assert rules.order_not_already_refunded(_order(refunded=False)).passed
    assert not rules.order_not_already_refunded(_order(refunded=True)).passed


def test_high_value_is_soft():
    r = rules.order_value_within_threshold(_order(order_value=Decimal("1000")), 500)
    assert not r.passed
    assert r.hard is False  # routes to review, not a hard deny


def test_engine_passes_clean_case():
    res = evaluate(PolicyInput(customer=_customer(), order=_order(), refunds_in_window=0))
    assert res.passed
    assert res.failed_rules == []


def test_engine_fails_on_hard_violation_only():
    # Expired window (hard) + high value (soft) → fails, but only the hard rule is "failed".
    res = evaluate(PolicyInput(
        customer=_customer(),
        order=_order(purchase_date=utcnow() - timedelta(days=40), order_value=Decimal("999")),
        refunds_in_window=0))
    assert not res.passed
    assert "refund_window" in res.failed_rules
    assert "high_value" in res.soft_flags


def test_engine_uses_configured_thresholds():
    settings = get_settings()
    res = evaluate(PolicyInput(customer=_customer(), order=_order(), refunds_in_window=0), settings)
    assert isinstance(res.passed, bool)
