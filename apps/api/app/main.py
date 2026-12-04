"""Ledgerline API.

State in M6: instruments, bars, and versioned analysis reports live in
PostgreSQL; identity is a signed demo session shared with the web app; the
instrument universe and every bar are synthetic reference data. The
deterministic engine runs locally and exposes its versions. Evidence-bound
narration is optional and fail-closed: without a configured provider the stored
report remains deterministic and the narrative status is unavailable. The
analysis copilot answers only from stored evidence and never calls a model.
Users can title, annotate, regenerate, compare, export, soft-delete, and restore
stored analyses; versions remain immutable. There is no licensed market feed
and no execution path.

Run (loopback only):
    uvicorn app.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ledgerline_analytics.config import ENGINE_VERSION, METHOD_VERSION

from .auth.safety import RedactSecrets
from .config import settings
from .production import problems
from .narration.status import startup_line
from .db import SessionLocal
from .providers import get_provider
from .repositories import instruments as repo
from .repositories import users
from .routers import account, analyses, auth, instruments, meta, watchlist

logger = logging.getLogger("ledgerline.api")

VERSION = "0.6.0"


def create_app() -> FastAPI:
    logging.getLogger("uvicorn.access").addFilter(RedactSecrets())
    # uvicorn's logger, so the line shows without any logging setup.
    logging.getLogger("uvicorn.error").info(startup_line(settings))
    unsafe = problems(settings)
    if unsafe:
        raise RuntimeError("Refusing to start: " + "; ".join(unsafe))
    application = FastAPI(
        # The interactive documentation is a local development aid.
        openapi_url="/openapi.json" if settings.is_local else None,
        title="Ledgerline API",
        version=VERSION,
        description=(
            "Instrument reference data, watchlists, profile, and entitlements for "
            "the Ledgerline research workspace. No execution path, no licensed "
            "market data, no price history."
        ),
        docs_url="/docs" if settings.is_local else None,
        redoc_url=None,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.web_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Idempotency-Key"],
        max_age=600,
    )

    @application.middleware("http")
    async def response_headers(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        response = await call_next(request)
        response.headers["x-request-id"] = request_id
        response.headers["x-content-type-options"] = "nosniff"
        response.headers["referrer-policy"] = "no-referrer"
        response.headers["cache-control"] = "no-store"
        return response

    # An account deleted while one of its requests was waiting its turn.
    @application.exception_handler(users.NotFound)
    async def account_gone(request: Request, exc: users.NotFound):
        return JSONResponse(status_code=401, content={"detail": {"code": "unauthorized", "message": "This session is no longer valid."}})

    @application.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.exception("database error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=503,
            content={
                "detail": {
                    "code": "database_unavailable",
                    "message": "The database is not reachable. Nothing was changed.",
                }
            },
        )

    api = APIRouter(prefix="/v1")
    api.include_router(auth.router)
    api.include_router(meta.router)
    api.include_router(instruments.router)
    api.include_router(account.router)
    api.include_router(watchlist.router)
    api.include_router(analyses.router)

    @api.get("/live")
    def live() -> dict:
        """Is the process up? Touches nothing else."""

        return {"status": "ok"}

    @api.get("/health")
    def health() -> dict:
        instruments = 0
        try:
            with SessionLocal() as db:
                db.execute(text("select 1"))
                instruments = repo.count_active(db)
            database = "ok"
        except SQLAlchemyError:
            database = "unavailable"
        provider = get_provider().status()
        return {
            "status": "ok" if database == "ok" else "degraded",
            "service": "ledgerline-api",
            "version": VERSION,
            "database": database,
            "instruments": instruments,
            "engineConnected": True,
            "engineVersion": ENGINE_VERSION,
            "methodVersion": METHOD_VERSION,
            "provider": provider.name,
        }

    application.include_router(api)
    return application


app = create_app()
