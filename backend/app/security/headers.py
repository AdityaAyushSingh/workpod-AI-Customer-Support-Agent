"""The request security gate (Starlette middleware) + CORS configuration.

Every request passes through here *before* business logic:
  • binds a `request_id` for log correlation,
  • enforces a per-IP token-bucket rate limit (429 on breach),
  • attaches strict security headers (CSP, HSTS, frame/nosniff, referrer) to the response.
"""

from __future__ import annotations

import uuid

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import get_settings
from app.security.rate_limit import RateLimiter

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    "Permissions-Policy": "geolocation=(), microphone=(self)",
}


class SecurityGateMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        settings = get_settings()
        self.limiter = RateLimiter(rate_per_minute=settings.rate_limit_per_minute)
        self.log = structlog.get_logger("security")

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        client_ip = request.client.host if request.client else "unknown"

        structlog.contextvars.bind_contextvars(request_id=request_id, ip=client_ip,
                                               path=request.url.path)
        try:
            # Rate limit everything except CORS pre-flight.
            if request.method != "OPTIONS" and not self.limiter.allow(client_ip):
                self.log.warning("rate_limited")
                resp: Response = JSONResponse(
                    {"detail": "Too many requests"}, status_code=429)
            else:
                resp = await call_next(request)
            for key, value in _SECURITY_HEADERS.items():
                resp.headers.setdefault(key, value)
            resp.headers["X-Request-ID"] = request_id
            return resp
        finally:
            structlog.contextvars.clear_contextvars()


def install_security(app: FastAPI) -> None:
    settings = get_settings()
    app.add_middleware(SecurityGateMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
