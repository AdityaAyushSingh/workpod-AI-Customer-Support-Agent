"""Strict input validation + sanitisation.

Identifiers are validated against tight regexes before they are ever used to look anything
up — this prevents lookup-injection and keeps malformed input out of the agent. Free-text
messages are length-capped and stripped of control characters.
"""

from __future__ import annotations

import re

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
ORDER_RE = re.compile(r"^ORD-[A-Z0-9]{2,}$", re.IGNORECASE)
CUSTOMER_RE = re.compile(r"^CUST-\d{2,}$", re.IGNORECASE)
ZIP_RE = re.compile(r"^\d{5}$")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def validate_email(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip()
    return v.lower() if EMAIL_RE.match(v) else None


def validate_order_id(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip().upper()
    return v if ORDER_RE.match(v) else None


def validate_customer_id(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip().upper()
    return v if CUSTOMER_RE.match(v) else None


def validate_zip(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip()
    return v if ZIP_RE.match(v) else None


def clean_message(text: str, max_chars: int) -> str:
    """Strip control chars and hard-cap length."""
    text = _CONTROL_RE.sub("", text or "")
    return text[:max_chars].strip()


def too_long(text: str, max_chars: int) -> bool:
    return len(text or "") > max_chars
