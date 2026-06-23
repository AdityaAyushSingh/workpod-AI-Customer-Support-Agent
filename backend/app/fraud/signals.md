# Fraud & Trust — Signals, Weights & Thresholds

All values below are computed in **code** (`app/fraud/*`) and configurable via
`app/config.py`. The LLM never sets or overrides them.

## 1. Trust / Karma score (`karma.py`)

```
karma = clamp(0, 100,
    base_karma                         # seeded per customer
  + tier_bonus                         # STANDARD 0 · SILVER 3 · GOLD 6 · PLATINUM 10
  + tenure_bonus                       # min(10, account_age_days / 180)
  + completed_orders_bonus             # min(8, lifetime_orders × 1.5)
  − refund_penalty                     # refund_ratio × 20
  − denied_penalty                     # recent_denied × 5
  − suspended_penalty)                 # 15 if account SUSPENDED
# FRAUD_FLAGGED ⇒ score capped at 5 (BLOCKED)
```

| Band | Range |
|------|-------|
| TRUSTED | ≥ 75 |
| NEUTRAL | 40–74 |
| RISKY | 15–39 |
| BLOCKED | < 15 or fraud-flagged |

## 2. Fraud-risk predictor (`risk.py`)

`fraud_score = Σ (weight × normalised_feature)` ∈ [0, 1]

| Feature | Weight | Meaning |
|---------|:------:|---------|
| refund_ratio | 0.20 | lifetime refunds ÷ orders (2× ⇒ 1.0) |
| velocity | 0.20 | refunds in 6 mo / runtime request burst |
| value_anomaly | 0.20 | order value vs the customer's *other* orders (10× ⇒ 1.0) |
| account_age | 0.10 | newer accounts are riskier (≥180 days ⇒ 0) |
| recent_denied | 0.10 | recent denied refund attempts |
| tier | 0.10 | PLATINUM 0 · GOLD 0.1 · SILVER 0.25 · STANDARD 0.4 |
| account_status | 0.10 | FRAUD_FLAGGED 1.0 · SUSPENDED 0.6 |

| Band | Range |
|------|-------|
| LOW | < 0.34 |
| MEDIUM | 0.34 – 0.66 |
| HIGH | > 0.66 |

## 3. Pattern flagger (`patterns.py`)

| Pattern | Severity | Trigger |
|---------|:--------:|---------|
| FRAUD_FLAGGED_ACCOUNT | HIGH | account is fraud-flagged |
| SERIAL_REFUNDER | HIGH / MED | refund ratio ≥ 1.0 / ≥ 0.5 |
| VELOCITY_SPIKE | HIGH | ≥ N requests in the velocity window or ≥ 3 refunds / 6 mo |
| VALUE_ANOMALY | HIGH / MED | order ≥ 5× / 3× the customer's usual value |
| DIGITAL_DOWNLOAD_ABUSE | MED | refund on an already-downloaded digital item |
| NEW_ACCOUNT_HIGH_VALUE | HIGH | account < 14 days old with a ≥ $300 order |
| IDENTITY_MISMATCH | HIGH | identity details don't match records |

## 4. Assessor routing (`assessor.py`)

- Each **HIGH-severity pattern** and a **RISKY karma band** escalate the fraud band by one
  level (capped at HIGH).
- **DENY (fraud):** fraud-flagged, BLOCKED karma, or HIGH band **with** a high-severity
  pattern.
- **HUMAN REVIEW:** MEDIUM band, or HIGH band without a strong pattern, or any uncertainty.
- **CONTINUE → policy:** LOW band.

> Uncertainty is **always** escalated to a human — it is never auto-denied.
