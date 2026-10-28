# backend/app/main.py
"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_router
from app.api.routes import health
from app.auth.clerk import ClerkVerifier
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.session import create_db_engine, create_session_factory

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    # Fail at startup (loudly) if storage cannot be created.
    for directory in (settings.storage_dir, settings.faiss_dir):
        directory.mkdir(parents=True, exist_ok=True)

    engine = create_db_engine(settings)  # lazy: does not connect yet
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)

    if not settings.clerk_configured:
        logger.warning(
            "clerk_not_configured",
            extra={"effect": "protected endpoints return 503 until Clerk settings are provided"},
        )
    logger.info("application_started", extra={"app_env": settings.app_env, "version": __version__})
    try:
        yield
    finally:
        engine.dispose()
        logger.info("application_stopped")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    app.state.settings = settings
    app.state.clerk_verifier = ClerkVerifier(settings)

    # Added first = inner. RequestContext is added last so it is outermost.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,  # we use Bearer tokens, not cookies
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(api_router)
    return app


app = create_app()