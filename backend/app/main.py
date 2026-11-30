# backend/app/main.py
"""FastAPI application factory."""

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, sessionmaker

from app import __version__
from app.api.router import api_router
from app.api.routes import health
from app.auth.clerk import ClerkVerifier
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.openapi import use_binary_file_format
from app.core.ratelimit import SlidingWindowRateLimiter
from app.core.upload_limit import UploadSizeLimitMiddleware
from app.db.session import create_db_engine, create_session_factory
from app.embeddings.base import Embedder
from app.embeddings.factory import build_embedder
from app.ingestion.pipeline import process_document, recover_unfinished_documents
from app.ingestion.runner import JobRunner, ThreadPoolJobRunner
from app.llm.base import LLMClient
from app.llm.factory import build_llm
from app.retrieval.faiss_store import CollectionIndexStore
from app.storage.files import DocumentStorage

logger = logging.getLogger(__name__)

# Every HTTP method the frontend uses. PUT is needed by "edit chat message"; without it the
# browser's CORS preflight is refused and the request is never sent.
CORS_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]


def _recover_documents(settings: Settings, session_factory, runner: JobRunner) -> None:
    """Re-queue documents a previous run left unfinished. Never blocks startup."""
    if settings.app_env == "test":
        return  # tests must never touch a configured database
    try:
        queued = recover_unfinished_documents(session_factory, runner.submit)
        if queued:
            logger.info("documents_requeued_at_startup", extra={"count": queued})
    except Exception:
        logger.warning("startup_recovery_skipped", exc_info=True)


def _warm_up_embedder(embedder) -> None:
    """Load the embedding model in the background so the first chat/search is not slow.

    The first request used to load the model (10-60 s) and hit the browser timeout; a retry then
    answered at once because the server had finished loading in the meantime.
    """
    if embedder is None:
        return

    def run() -> None:
        try:
            _ = embedder.dimension  # loads the model
            embedder.embed_query("warm up")
            logger.info("embedder_warmed_up")
        except Exception:
            logger.warning("embedder_warm_up_failed", exc_info=True)

    threading.Thread(target=run, name="embedder-warmup", daemon=True).start()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings

    # Fail at startup (loudly) if storage cannot be created.
    for directory in (settings.storage_dir, settings.faiss_dir):
        directory.mkdir(parents=True, exist_ok=True)
    app.state.storage.cleanup_stale_tmp()

    engine = None
    session_factory = app.state.session_factory_override

    if session_factory is None:
        engine = create_db_engine(settings)  # lazy: does not connect yet
        session_factory = create_session_factory(engine)

    app.state.engine = engine
    app.state.session_factory = session_factory

    runner = app.state.job_runner_override
    owns_runner = runner is None

    if runner is None:
        runner = ThreadPoolJobRunner(
            partial(
                process_document,
                session_factory=session_factory,
                settings=settings,
                embedder=app.state.embedder,
                index_store=app.state.index_store,
            ),
            workers=settings.ingestion_workers,
        )

    app.state.job_runner = runner
    _recover_documents(settings, session_factory, runner)

    if not settings.clerk_configured:
        logger.warning(
            "clerk_not_configured",
            extra={
                "effect": "protected endpoints return 503 until Clerk settings are provided"
            },
        )
    elif settings.clerk_jwt_key is None and not settings.clerk_issuer:
        logger.warning(
            "clerk_no_local_key",
            extra={
                "effect": (
                    "every new token is verified with a network call to Clerk; set CLERK_ISSUER "
                    "(or CLERK_JWT_KEY) to verify locally"
                )
            },
        )

    if app.state.embedder is None:
        logger.warning(
            "embedding_not_configured",
            extra={"effect": "documents are not embedded and search returns 503"},
        )

    if app.state.llm is None:
        logger.warning(
            "llm_not_configured",
            extra={
                "effect": (
                    "the answer endpoint returns 503 until "
                    "LLM_API_KEY and LLM_MODEL are set"
                )
            },
        )

    logger.info(
        "application_started",
        extra={"app_env": settings.app_env, "version": __version__},
    )

    if settings.app_env != "test":
        threading.Thread(
            target=app.state.clerk_verifier.prefetch_keys, name="clerk-keys", daemon=True
        ).start()
        if settings.embedding_warmup:
            _warm_up_embedder(app.state.embedder)
    try:
        yield
    finally:
        if owns_runner:
            runner.shutdown()

        if engine is not None:
            engine.dispose()

        close = getattr(app.state.llm, "close", None)
        if callable(close):
            close()

        logger.info("application_stopped")


def create_app(
    settings: Settings | None = None,
    *,
    session_factory: sessionmaker[Session] | None = None,
    job_runner: JobRunner | None = None,
    embedder: Embedder | None = None,
    llm: LLMClient | None = None,
    index_store: CollectionIndexStore | None = None,
) -> FastAPI:
    """Build the application.

    Keyword arguments allow tests to inject a database, job runner, embedder,
    LLM client, and index store. Missing clients are built from settings.
    """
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
    app.state.llm_rate_limiter = SlidingWindowRateLimiter()
    app.state.clerk_verifier = ClerkVerifier(settings)
    app.state.storage = DocumentStorage(settings.storage_dir)

    app.state.session_factory_override = session_factory
    app.state.job_runner_override = job_runner

    app.state.embedder = embedder if embedder is not None else build_embedder(settings)
    app.state.llm = llm if llm is not None else build_llm(settings)

    app.state.index_store = (
        index_store
        if index_store is not None
        else CollectionIndexStore(settings.faiss_dir)
    )

    # Added first = innermost. Order: RequestContext -> CORS -> UploadSizeLimit -> routes.
    app.add_middleware(
        UploadSizeLimitMiddleware,
        max_body_bytes=settings.max_request_body_bytes,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,  # we use Bearer tokens, not cookies
        allow_methods=CORS_METHODS,
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=3600,  # browsers may cache the preflight for an hour
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    use_binary_file_format(app)
    app.include_router(health.router)
    app.include_router(api_router)

    return app


app = create_app()