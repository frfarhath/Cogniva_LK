# backend/tests/test_config.py
"""Settings validation."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_KEYS = [
    "DATABASE_URL",
    "CORS_ORIGINS",
    "APP_ENV",
    "LOG_LEVEL",
    "ENABLE_DOCS",
    "CLERK_SECRET_KEY",
    "CLERK_JWT_KEY",
    "CLERK_AUTHORIZED_PARTIES",
    "CLERK_ISSUER",
]

PRODUCTION = {
    "app_env": "production",
    "database_url": "postgresql+psycopg://u:p@db.example.com/app",
    "cors_origins": "https://app.example.com",
    "clerk_secret_key": "sk_test_placeholder",
    "clerk_authorized_parties": "https://app.example.com",
    "clerk_issuer": "https://example.clerk.accounts.dev",
}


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
    assert settings.clerk_configured is False


def test_database_password_not_in_repr():
    assert "cogniva_dev_password" not in repr(make())


def test_clerk_secrets_not_in_repr():
    settings = make(clerk_secret_key="sk_test_supersecret", clerk_jwt_key="PEMSECRET")
    text = repr(settings)
    assert "sk_test_supersecret" not in text
    assert "PEMSECRET" not in text


def test_production_requires_explicit_database_url():
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        make(app_env="production")


def test_production_rejects_wildcard_cors():
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        make(**{**PRODUCTION, "cors_origins": "*"})


def test_production_accepts_explicit_safe_values():
    settings = make(**PRODUCTION)
    assert settings.app_env == "production"
    assert settings.clerk_configured is True


@pytest.mark.parametrize(
    ("override", "expected"),
    [
        ({"clerk_secret_key": None}, "CLERK_SECRET_KEY or CLERK_JWT_KEY"),
        ({"clerk_authorized_parties": ""}, "CLERK_AUTHORIZED_PARTIES"),
        ({"clerk_issuer": None}, "CLERK_ISSUER"),
    ],
)
def test_production_requires_clerk_settings(override, expected):
    with pytest.raises(ValidationError, match=expected):
        make(**{**PRODUCTION, **override})


def test_cors_origins_are_trimmed_and_slashes_removed():
    settings = make(cors_origins=" https://a.example.com/ , http://localhost:3000 ")
    assert settings.cors_origins_list == ["https://a.example.com", "http://localhost:3000"]


def test_invalid_cors_origin_and_database_scheme_rejected():
    with pytest.raises(ValidationError):
        make(cors_origins="localhost:3000")
    with pytest.raises(ValidationError):
        make(database_url="mysql://u:p@localhost/db")


def test_authorized_parties_are_normalized():
    settings = make(clerk_authorized_parties=" http://localhost:3000/ ,https://app.example.com ")
    assert settings.clerk_authorized_parties_list == [
        "http://localhost:3000",
        "https://app.example.com",
    ]


@pytest.mark.parametrize("value", ["*", "localhost:3000"])
def test_invalid_authorized_parties_rejected(value):
    with pytest.raises(ValidationError):
        make(clerk_authorized_parties=value)


def test_blank_clerk_values_mean_not_set():
    settings = make(clerk_secret_key="  ", clerk_jwt_key="", clerk_issuer=" ")
    assert settings.clerk_secret_key is None
    assert settings.clerk_jwt_key is None
    assert settings.clerk_issuer is None


def test_jwt_key_escaped_newlines_become_real_newlines():
    settings = make(clerk_jwt_key="-----BEGIN PUBLIC KEY-----\\nABC\\n-----END PUBLIC KEY-----")
    assert settings.clerk_jwt_key.get_secret_value().count("\n") == 2


def test_issuer_must_be_https_and_trailing_slash_removed():
    assert make(clerk_issuer="https://x.clerk.accounts.dev/").clerk_issuer == (
        "https://x.clerk.accounts.dev"
    )
    with pytest.raises(ValidationError):
        make(clerk_issuer="http://x.clerk.accounts.dev")


def test_clerk_configured_needs_a_key_and_authorized_parties():
    assert make(clerk_secret_key="sk_test_x").clerk_configured is False
    assert make(clerk_authorized_parties="http://localhost:3000").clerk_configured is False
    assert (
        make(clerk_secret_key="sk_test_x", clerk_authorized_parties="http://localhost:3000")
    ).clerk_configured is True

