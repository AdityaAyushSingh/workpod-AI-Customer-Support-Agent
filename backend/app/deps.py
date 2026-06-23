"""FastAPI dependencies: the data store, the current admin (JWT), and CSRF enforcement."""

from __future__ import annotations

from fastapi import Cookie, Depends, Header, HTTPException, status

from app.data.repository import DataStore
from app.data.store import get_store
from app.security.auth import decode_token
from app.security.csrf import verify_csrf


def get_db() -> DataStore:
    return get_store()


async def get_current_admin(
    authorization: str | None = Header(default=None),
    admin_token: str | None = Cookie(default=None),
) -> str:
    """Resolve the admin subject from a Bearer header or the httpOnly cookie."""
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
    elif admin_token:
        token = admin_token

    claims = decode_token(token) if token else None
    if not claims or claims.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Not authenticated")
    return claims["sub"]


async def require_csrf(x_csrf_token: str | None = Header(default=None)) -> None:
    if not verify_csrf(x_csrf_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Invalid or missing CSRF token")


# Re-usable dependency aliases
DbDep = Depends(get_db)
AdminDep = Depends(get_current_admin)
CsrfDep = Depends(require_csrf)
