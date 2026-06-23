"""Customer identity verification (anti-impersonation).

A refund is only processed for a verified identity. Verification requires the order to
belong to the resolved customer AND an ownership factor (`shippingZip`) to match, plus the
provided email (when given) to match the record. Anything short of that is *not verified* —
no PII is revealed and no approval is possible.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.data.models import Customer, Order


@dataclass
class IdentityResult:
    verified: bool
    mismatches: list[str]

    @property
    def mismatch(self) -> bool:
        return not self.verified and len(self.mismatches) > 0

    def as_dict(self) -> dict:
        return {"verified": self.verified, "mismatches": self.mismatches}


def verify_identity(
    customer: Customer,
    order: Order,
    provided_email: str | None,
    provided_zip: str | None,
) -> IdentityResult:
    mismatches: list[str] = []

    # The order must belong to this customer.
    if order.customer_id != customer.id:
        mismatches.append("order_ownership")

    # Email, when supplied, must match.
    if provided_email and provided_email.strip().lower() != customer.email.lower():
        mismatches.append("email")

    # Ownership factor: shipping ZIP is required and must match.
    if not provided_zip:
        mismatches.append("zip_missing")
    elif provided_zip.strip() != order.shipping_zip:
        mismatches.append("zip")

    verified = len(mismatches) == 0
    return IdentityResult(verified=verified, mismatches=mismatches)
