"""Admin authentication — bcrypt password hashing, JWT issuance, and login lockout.

Passwords are hashed with bcrypt and verified in constant time. JWTs are short-lived and
carry the admin subject. A simple in-memory throttle locks an identity out after too many
failed attempts (credential-stuffing / brute-force defence).
"""

from __future__ import annotations

import time

import bcrypt
import jwt

from app.config import get_settings

_ALGORITHM = "HS256"

# identity -> (failure_count, locked_until_epoch)
_attempts: dict[str, tuple[int, float]] = {}
_LOCK_SECONDS = 300


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except (ValueError, TypeError):
        return False


def create_token(subject: str) -> str:
    settings = get_settings()
    now = int(time.time())
    payload = {
        "sub": subject,
        "role": "admin",
        "iat": now,
        "exp": now + settings.jwt_expire_minutes * 60,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=_ALGORITHM)


def decode_token(token: str) -> dict | None:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[_ALGORITHM])
    except jwt.PyJWTError:
        return None


# --- login throttle ---------------------------------------------------------
def is_locked(identity: str) -> bool:
    entry = _attempts.get(identity)
    if not entry:
        return False
    _, locked_until = entry
    return time.time() < locked_until


def record_failure(identity: str, max_attempts: int) -> bool:
    """Record a failed login. Returns True if the identity is now locked."""
    count, _ = _attempts.get(identity, (0, 0.0))
    count += 1
    locked_until = time.time() + _LOCK_SECONDS if count >= max_attempts else 0.0
    _attempts[identity] = (count, locked_until)
    return locked_until > 0


def reset_failures(identity: str) -> None:
    _attempts.pop(identity, None)
