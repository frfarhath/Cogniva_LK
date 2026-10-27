# backend/app/api/routes/health.py
"""Liveness and readiness probes. They never reveal credentials or internal details."""

import logging
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import get_app_settings, get_db_session
from app.core.config import Settings
from app.schemas.health import LiveResponse, ReadyResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=LiveResponse)
def live() -> LiveResponse:
    """The process is up. Does not touch any dependency."""
    return LiveResponse(status="ok")


def _check_database(db: Session) -> str:
    try:
        db.execute(text("SELECT 1"))
        return "ok"
    except SQLAlchemyError:
        logger.warning("readiness_database_check_failed", exc_info=True)
        return "failed"


def _check_directory_writable(directory: Path) -> bool:
    try:
        with tempfile.TemporaryFile(dir=directory):
            return True
    except OSError:
        return False


def _check_storage(settings: Settings) -> str:
    if all(_check_directory_writable(d) for d in (settings.storage_dir, settings.faiss_dir)):
        return "ok"
    logger.warning("readiness_storage_check_failed")
    return "failed"


@router.get("/ready", response_model=ReadyResponse, responses={503: {"model": ReadyResponse}})
def ready(
    response: Response,
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> ReadyResponse:
    """The app can serve requests: database reachable and storage directories writable."""
    checks = {"database": _check_database(db), "storage": _check_storage(settings)}
    all_ok = all(value == "ok" for value in checks.values())
    if not all_ok:
        response.status_code = 503
    return ReadyResponse(status="ready" if all_ok else "not_ready", checks=checks)