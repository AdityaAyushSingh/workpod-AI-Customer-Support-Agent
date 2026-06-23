"""FastAPI application entrypoint.

Wires logging, the cross-cutting security gate (headers, CORS, rate-limit), and all routers.
On startup the in-memory store is seeded (CRM + admin) so the app is demo-ready with no DB.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.api import (
    routes_admin,
    routes_auth,
    routes_chat,
    routes_health,
    routes_review,
    routes_voice,
)
from app.config import get_settings
from app.data.seed import seed_admin, seed_store
from app.data.store import get_store
from app.logging_config import configure_logging
from app.security.headers import install_security

configure_logging()
log = structlog.get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = get_store()
    await store.connect()          # opens the SQLite DB (no-op for in-memory)
    await seed_store(store)        # seeds only if the store is empty
    await seed_admin(store)
    stats = await store.stats()
    log.info("startup_complete", **stats)
    yield
    await store.close()
    log.info("shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="AI Customer Support Agent — refund processing (policy + fraud + security).",
        lifespan=lifespan,
    )
    install_security(app)

    app.include_router(routes_health.router)
    app.include_router(routes_auth.router)
    app.include_router(routes_chat.router)
    app.include_router(routes_voice.router)
    app.include_router(routes_admin.router)
    app.include_router(routes_review.router)
    return app


app = create_app()
