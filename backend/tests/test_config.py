# backend/tests/test_config.py
"""Settings validation."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_KEYS = ["DATABASE_URL", "CORS_ORIGINS", "APP_ENV", "LOG_LEVEL", "ENABLE_DOCS"]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_development_defaults_work_without_env_file():
    settings = make(app_env="development")
    assert settings.cors_origins_list == ["http://localhost:3000"]
    assert settings.log_level == "INFO"


def test_database_password_not_in_repr():
    assert "cogniva_dev_password" not in repr(make())


def test_production_requires_explicit_database_url():
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        make(app_env="production")


def test_production_rejects_wildcard_cors():
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        make(
            app_env="production",
            database_url="postgresql+psycopg://u:p@db.example.com/app",
            cors_origins="*",
        )


def test_production_accepts_explicit_safe_values():
    settings = make(
        app_env="production",
        database_url="postgresql+psycopg://u:p@db.example.com/app",
        cors_origins="https://app.example.com",
    )
    assert settings.app_env == "production"


def test_cors_origins_are_trimmed_and_slashes_removed():
    settings = make(cors_origins=" https://a.example.com/ , http://localhost:3000 ")
    assert settings.cors_origins_list == ["https://a.example.com", "http://localhost:3000"]


def test_invalid_cors_origin_and_database_scheme_rejected():
    with pytest.raises(ValidationError):
        make(cors_origins="localhost:3000")
    with pytest.raises(ValidationError):
        make(database_url="mysql://u:p@localhost/db")