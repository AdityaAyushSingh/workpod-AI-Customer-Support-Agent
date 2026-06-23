"""Stateless CSRF tokens (HMAC-signed).

A token is `random.signature`, where signature = HMAC(jwt_secret, random). Verifying only
needs the secret, so no server-side session store is required. Admin mutations must present
a valid token in the `X-CSRF-Token` header.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from app.config import get_settings


def _sign(nonce: str) -> str:
    secret = get_settings().jwt_secret.encode()
    return hmac.new(secret, nonce.encode(), hashlib.sha256).hexdigest()


def issue_csrf() -> str:
    nonce = secrets.token_urlsafe(16)
    return f"{nonce}.{_sign(nonce)}"


def verify_csrf(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    nonce, signature = token.rsplit(".", 1)
    return hmac.compare_digest(signature, _sign(nonce))
