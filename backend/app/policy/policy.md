# Refund Policy

This document is the human-readable companion to the **executable** rules in
`app/policy/rules.py`. Every rule below is enforced by code — the AI agent explains the
outcome but never decides it.

## Hard rules (failure → refund **denied**)

| # | Rule | Requirement |
|---|------|-------------|
| 1 | **Account status** | The account must not be fraud-flagged. |
| 2 | **Delivered only** | The order must have `delivery_status = DELIVERED`. |
| 3 | **Refund window** | The request must be within **30 days** of purchase. |
| 4 | **Digital downloads** | A **digital** product that has already been **downloaded** is not refundable. |
| 5 | **Refund limit** | At most **2 refunds within any 6-month window**. |
| 6 | **No double refund** | An order that was already refunded cannot be refunded again. |

## Soft rule (failure → **human review**, not denial)

| # | Rule | Requirement |
|---|------|-------------|
| 7 | **High value** | Orders above the high-value threshold (default **$500**) are escalated to a human specialist rather than auto-approved. |

## Decision principle

A refund is **APPROVED** only when **all hard rules pass**, the customer's **identity is
verified**, the **fraud risk is LOW**, the **trust/karma** score is above the blocked
floor, the refund **amount ≤ order value**, and the order has not already been refunded.

If any of these is missing, errored, or ambiguous, the request is **never auto-approved**:
clear violations are **denied** with the specific reason, and any **uncertainty** is routed
to **human review**.

> Thresholds (window length, refund limit, high-value amount) are configurable via
> environment variables — see `app/config.py`.
