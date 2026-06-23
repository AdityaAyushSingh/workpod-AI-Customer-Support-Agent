"""Admin auth routes: login (JWT in an httpOnly cookie, rate-limited + lockout) and CSRF."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status

from app.config import get_settings
from app.deps import DbDep
from app.schemas.auth import CsrfResponse, LoginRequest, LoginResponse
from app.security import auth, csrf

router = APIRouter(prefix="/api/auth", tags=["auth"])

COOKIE_NAME = "admin_token"


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, response: Response, store=DbDep) -> LoginResponse:
    settings = get_settings()
    identity = body.email.strip().lower()

    if auth.is_locked(identity):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Too many failed attempts; try again later.")

    admin = await store.get_admin_by_email(identity)
    ok = admin is not None and auth.verify_password(body.password, admin.password_hash)
    if not ok:
        locked = auth.record_failure(identity, settings.login_max_attempts)
        await store.append_audit(actor="system", event="LOGIN_FAILED",
                                 payload={"email": identity}, run_id=None)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Account locked due to repeated failures." if locked else "Invalid credentials.")

    auth.reset_failures(identity)
    token = auth.create_token(identity)
    response.set_cookie(
        key=COOKIE_NAME, value=token, httponly=True,
        secure=settings.environment != "development", samesite="lax",
        max_age=settings.jwt_expire_minutes * 60, path="/",
    )
    await store.append_audit(actor=f"human:{identity}", event="LOGIN", payload={}, run_id=None)
    return LoginResponse(ok=True, email=identity,
                         expires_in_minutes=settings.jwt_expire_minutes)


@router.post("/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/csrf", response_model=CsrfResponse)
async def get_csrf() -> CsrfResponse:
    return CsrfResponse(csrf_token=csrf.issue_csrf())
