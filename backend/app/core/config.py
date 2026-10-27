# backend/app/core/config.py
"""Application settings, loaded from environment variables and an optional .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Local-development URL only. Production must provide its own DATABASE_URL.
DEFAULT_DEV_DATABASE_URL = (
    "postgresql+psycopg://cogniva:cogniva_dev_password@localhost:5432/cogniva"
)


class Settings(BaseSettings):
    """Validated configuration. Unknown environment variables are ignored."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Cogniva LK"
    app_env: Literal["development", "test", "production"] = "development"
    enable_docs: bool = True
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["console", "json"] = "console"

    # Database (SecretStr so the password never appears in repr() or logs)
    database_url: SecretStr = SecretStr(DEFAULT_DEV_DATABASE_URL)
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout_seconds: int = Field(default=30, ge=1, le=300)
    db_pool_recycle_seconds: int = Field(default=1800, ge=30)
    db_echo: bool = False

    # HTTP and storage
    cors_origins: str = "http://localhost:3000"
    storage_dir: Path = Path("data/storage")
    faiss_dir: Path = Path("data/faiss")

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql"):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL (postgresql+psycopg://...)")
        return value

    @field_validator("cors_origins")
    @classmethod
    def _check_cors_origins(cls, value: str) -> str:
        origins = [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
        for origin in origins:
            if origin != "*" and not origin.startswith(("http://", "https://")):
                raise ValueError(f"Invalid CORS origin: {origin!r}. Use http(s)://host[:port].")
        return ",".join(origins)

    @field_validator("storage_dir", "faiss_dir")
    @classmethod
    def _resolve_dir(cls, value: Path) -> Path:
        return value.expanduser().resolve()

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        if self.app_env == "production":
            if self.database_url.get_secret_value() == DEFAULT_DEV_DATABASE_URL:
                raise ValueError("DATABASE_URL must be set explicitly when APP_ENV=production")
            if "*" in self.cors_origins_list:
                raise ValueError("CORS_ORIGINS must not contain '*' when APP_ENV=production")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o for o in self.cors_origins.split(",") if o]


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached)."""
    return Settings()