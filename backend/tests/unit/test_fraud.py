"""Fraud subsystem boundary tests: karma bands, risk bands, patterns, assessor routing."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from app.config import get_settings
from app.data.models import (
    AccountStatus,
    Customer,
    CustomerTier,
    KarmaBand,
    Order,
    ProductType,
    utcnow,
)
from app.fraud import karma, patterns, risk
from app.fraud.assessor import RiskRouting, assess

S = get_settings()


def _customer(**kw) -> Customer:
    base = dict(customer_id="CUST-9001", name="T", email="t@example.com",
                signup_date=utcnow() - timedelta(days=365))
    base.update(kw)
    return Customer(**base)


def _order(**kw) -> Order:
    base = dict(order_id="ORD-90001", customer_id="x", product="Thing",
                order_value=Decimal("100.00"), purchase_date=utcnow() - timedelta(days=5),
                shipping_zip="12345")
    base.update(kw)
    return Order(**base)


def _stats(**kw) -> dict:
    base = dict(lifetime_orders=5, lifetime_refunds=0, refund_ratio=0.0, refunds_6mo=0,
                mean_order_value=100.0, account_age_days=365, recent_denied=0)
    base.update(kw)
    return base


# --------------------------------------------------------------------- karma
def test_karma_band_thresholds():
    assert karma.band_for(75, S) == KarmaBand.TRUSTED
    assert karma.band_for(74.9, S) == KarmaBand.NEUTRAL
    assert karma.band_for(40, S) == KarmaBand.NEUTRAL
    assert karma.band_for(39.9, S) == KarmaBand.RISKY
    assert karma.band_for(15, S) == KarmaBand.RISKY
    assert karma.band_for(14.9, S) == KarmaBand.BLOCKED


def test_fraud_flagged_forced_blocked():
    score, band, _ = karma.compute_karma(
        _customer(account_status=AccountStatus.FRAUD_FLAGGED, karma_score=90), _stats(), S)
    assert score <= 5.0
    assert band == KarmaBand.BLOCKED


def test_high_refund_ratio_lowers_karma():
    clean, _, _ = karma.compute_karma(_customer(karma_score=60), _stats(refund_ratio=0.0), S)
    dirty, _, _ = karma.compute_karma(_customer(karma_score=60), _stats(refund_ratio=1.0), S)
    assert dirty < clean


# --------------------------------------------------------------------- risk
def test_fraud_band_thresholds():
    assert risk._band(0.0, S).value == "LOW"
    assert risk._band(0.33, S).value == "LOW"
    assert risk._band(0.5, S).value == "MEDIUM"
    assert risk._band(0.9, S).value == "HIGH"


def test_value_anomaly_raises_score():
    # 4 orders totalling 1600 (mean 400). A $1000 request is well above the others' mean.
    stats = _stats(lifetime_orders=4, mean_order_value=400.0)
    low, _, _ = risk.compute_fraud_risk(_customer(), _order(order_value=Decimal("50")), stats, 0, S)
    high, _, _ = risk.compute_fraud_risk(
        _customer(), _order(order_value=Decimal("1000")), stats, 0, S)
    assert high > low


# --------------------------------------------------------------------- patterns
def test_serial_refunder_pattern():
    matches = patterns.detect_patterns(_customer(), _order(), _stats(refund_ratio=1.2), 0, False, S)
    names = [m.pattern for m in matches]
    assert "SERIAL_REFUNDER" in names
    assert patterns.has_high_severity(matches)


def test_new_account_high_value_pattern():
    matches = patterns.detect_patterns(
        _customer(signup_date=utcnow() - timedelta(days=3)),
        _order(order_value=Decimal("500")), _stats(account_age_days=3), 0, False, S)
    assert "NEW_ACCOUNT_HIGH_VALUE" in [m.pattern for m in matches]


def test_digital_download_abuse_pattern():
    matches = patterns.detect_patterns(
        _customer(), _order(product_type=ProductType.DIGITAL, digital_downloaded=True),
        _stats(), 0, False, S)
    assert "DIGITAL_DOWNLOAD_ABUSE" in [m.pattern for m in matches]


def test_identity_mismatch_pattern():
    matches = patterns.detect_patterns(_customer(), _order(), _stats(), 0, True, S)
    assert "IDENTITY_MISMATCH" in [m.pattern for m in matches]


# --------------------------------------------------------------------- assessor routing
def test_assessor_continue_for_clean_trusted():
    profile = assess(_customer(tier=CustomerTier.PLATINUM, karma_score=95), _order(),
                     _stats(), 0, False, S)
    assert profile.routing == RiskRouting.CONTINUE
    assert profile.fraud_band.value == "LOW"


def test_assessor_denies_fraud_flagged():
    profile = assess(_customer(account_status=AccountStatus.FRAUD_FLAGGED, karma_score=8),
                     _order(), _stats(), 0, False, S)
    assert profile.routing == RiskRouting.DENY_FRAUD


def test_assessor_reviews_medium_uncertainty():
    # A serial-refunder-ish history without a hard block → review, never auto-deny.
    profile = assess(_customer(karma_score=45), _order(),
                     _stats(refund_ratio=0.6, refunds_6mo=1), 0, False, S)
    assert profile.routing in (RiskRouting.REVIEW, RiskRouting.CONTINUE)
    assert profile.routing != RiskRouting.DENY_FRAUD
