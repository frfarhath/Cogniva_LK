# backend/tests/conftest.py
"""Shared fixtures. No network, Clerk, LLM, or real database is needed in Phase 1."""

import os

# Must be set before importing the app so module-level create_app() uses test settings.
os.environ["APP_ENV"] = "test"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from app.api.dependencies import get_db_session  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


class FakeSession:
    """Stands in for a DB session in readiness tests."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def execute(self, *_args, **_kwargs):
        if self.fail:
            raise OperationalError("SELECT 1", {}, Exception("secret-host-details"))
        return None


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        storage_dir=tmp_path / "storage",
        faiss_dir=tmp_path / "faiss",
        log_level="WARNING",
    )


@pytest.fixture
def client(settings):
    app = create_app(settings)
    app.dependency_overrides[get_db_session] = lambda: FakeSession()
    with TestClient(app) as test_client:  # runs lifespan (creates storage dirs)
        yield test_client