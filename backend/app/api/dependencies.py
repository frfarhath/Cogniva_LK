# backend/app/api/dependencies.py
"""Shared FastAPI dependencies. (Authentication dependencies are added in Phase 2.)"""

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config import Settings


def get_app_settings(request: Request) -> Settings:
    """Settings the app was created with (makes tests independent of global state)."""
    return request.app.state.settings


def get_db_session(request: Request) -> Iterator[Session]:
    """One session per request. Services commit explicitly; uncommitted work is rolled back."""
    with request.app.state.session_factory() as session:
        yield session