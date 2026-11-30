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

_MIB = 1024 * 1024


def _normalize_origins(value: str, *, name: str, allow_wildcard: bool) -> str:
    """Trim, drop trailing slashes, and validate a comma-separated list of origins."""
    origins = [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
    for origin in origins:
        if origin == "*":
            if allow_wildcard:
                continue
            raise ValueError(f"{name} must not contain '*'")
        if not origin.startswith(("http://", "https://")):
            raise ValueError(f"Invalid {name} entry: {origin!r}. Use http(s)://host[:port].")
    return ",".join(origins)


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

    # Clerk authentication
    clerk_secret_key: SecretStr | None = None
    clerk_jwt_key: SecretStr | None = None
    clerk_authorized_parties: str = ""
    clerk_issuer: str | None = None

    # Uploads and ingestion
    max_upload_size_mb: int = Field(default=25, ge=1, le=500)
    max_files_per_upload: int = Field(default=10, ge=1, le=100)
    max_pdf_pages: int = Field(default=500, ge=1, le=5000)
    extraction_timeout_seconds: int = Field(default=120, ge=5, le=3600)
    max_extracted_chars: int = Field(default=3_000_000, ge=10_000)
    chunk_size: int = Field(default=1000, ge=200, le=4000)
    chunk_overlap: int = Field(default=150, ge=0)
    ingestion_workers: int = Field(default=2, ge=1, le=8)

    # Topics (Phase 4)
    topic_outline_min_entries: int = Field(default=3, ge=1, le=100)
    topic_max_level: int = Field(default=2, ge=1, le=6)
    topic_min_name_chars: int = Field(default=3, ge=1, le=50)
    topic_max_name_chars: int = Field(default=120, ge=20, le=200)
    topic_max_sections: int = Field(default=300, ge=10, le=5000)
    topic_heading_size_ratio: float = Field(default=1.15, ge=1.05, le=3.0)

    # Embeddings and retrieval (Phase 5). The model has no default: choose it in .env.
    embedding_model: str = ""
    embedding_device: str = "cpu"
    embedding_batch_size: int = Field(default=32, ge=1, le=512)
    # E5-family models need "query: " / "passage: ". Not stripped: the trailing space matters.
    embedding_query_prefix: str = ""
    embedding_passage_prefix: str = ""
    embedding_warmup: bool = True

   # Grounding and answers (Phase 6)
    evidence_min_score: float = Field(default=0.30, ge=-1.0, le=1.0)
    evidence_min_hits: int = Field(default=1, ge=1, le=20)
    faithfulness_min_support: float = Field(default=0.6, ge=0.0, le=1.0)
    answer_max_context_chars: int = Field(default=6000, ge=500, le=50_000)

    # LLM provider (Phase 7). The model has no default: choose it in .env.
    llm_provider: Literal["groq"] = "groq"
    llm_api_key: SecretStr | None = None
    llm_model: str = ""
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_timeout_seconds: float = Field(default=30.0, ge=1.0, le=300.0)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_max_output_tokens: int = Field(default=800, ge=16, le=8000)
    llm_temperature: float = Field(default=0.1, ge=0.0, le=2.0)

    # Rate limiting for LLM-backed endpoints. Zero disables the limit.
    llm_rate_limit_per_minute: int = Field(default=20, ge=0, le=10000)


    # Question generation (Phase 8)
    question_min_chunk_chars: int = Field(default=200, ge=50, le=4000)
    question_max_context_chars: int = Field(default=8000, ge=500, le=50_000)

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("embedding_model", "embedding_device")
    @classmethod
    def _strip_embedding_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql"):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL (postgresql+psycopg://...)")
        return value

    @field_validator("cors_origins")
    @classmethod
    def _check_cors_origins(cls, value: str) -> str:
        return _normalize_origins(value, name="CORS_ORIGINS", allow_wildcard=True)

    @field_validator("clerk_authorized_parties")
    @classmethod
    def _check_authorized_parties(cls, value: str) -> str:
        return _normalize_origins(value, name="CLERK_AUTHORIZED_PARTIES", allow_wildcard=False)

    @field_validator("clerk_secret_key", "clerk_jwt_key", mode="before")
    @classmethod
    def _clean_clerk_secret(cls, value: object) -> object:
        """Blank means "not set". Literal \\n in a .env value becomes a real newline (PEM keys)."""
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        if isinstance(value, str):
            value = value.strip().replace("\\n", "\n")
            if not value:
                return None
            if not value.isascii():
                raise ValueError(
                    "Clerk key contains non-ASCII characters. It was probably copied from a "
                    "masked display. Copy the full key again."
                )
            return value
        return value

    @field_validator("clerk_issuer", mode="before")
    @classmethod
    def _clean_clerk_issuer(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        value = value.strip().rstrip("/")
        if not value:
            return None
        if not value.startswith("https://"):
            raise ValueError("CLERK_ISSUER must start with https://")
        return value

    @field_validator("storage_dir", "faiss_dir")
    @classmethod
    def _resolve_dir(cls, value: Path) -> Path:
        return value.expanduser().resolve()

    @model_validator(mode="after")
    def _check_chunking(self) -> "Settings":
        if self.chunk_overlap > self.chunk_size // 2:
            raise ValueError("CHUNK_OVERLAP must not exceed half of CHUNK_SIZE")
        return self

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        if self.app_env == "production":
            if self.database_url.get_secret_value() == DEFAULT_DEV_DATABASE_URL:
                raise ValueError("DATABASE_URL must be set explicitly when APP_ENV=production")
            if "*" in self.cors_origins_list:
                raise ValueError("CORS_ORIGINS must not contain '*' when APP_ENV=production")
            if self.clerk_secret_key is None and self.clerk_jwt_key is None:
                raise ValueError(
                    "CLERK_SECRET_KEY or CLERK_JWT_KEY must be set when APP_ENV=production"
                )
            if not self.clerk_authorized_parties_list:
                raise ValueError("CLERK_AUTHORIZED_PARTIES must be set when APP_ENV=production")
            if not self.clerk_issuer:
                raise ValueError("CLERK_ISSUER must be set when APP_ENV=production")
        return self

    @field_validator("llm_api_key", mode="before")
    @classmethod
    def _clean_llm_key(cls, value: object) -> object:
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return None
            if not value.isascii():
                raise ValueError(
                    "LLM_API_KEY contains non-ASCII characters. Copy the full key again."
    )
        return value

    @field_validator("llm_model")
    @classmethod
    def _strip_llm_model(cls, value: str) -> str:
        return value.strip()

    @field_validator("llm_base_url")
    @classmethod
    def _check_llm_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not value.startswith(("https://", "http://")):
            raise ValueError("LLM_BASE_URL must start with https:// (or http:// for local tests)")
        return value

    @property
    def llm_configured(self) -> bool:
        return self.llm_api_key is not None and bool(self.llm_model)

    @property
    def cors_origins_list(self) -> list[str]:
        return [o for o in self.cors_origins.split(",") if o]

    @property
    def clerk_authorized_parties_list(self) -> list[str]:
        return [o for o in self.clerk_authorized_parties.split(",") if o]

    @property
    def clerk_configured(self) -> bool:
        """True when token verification can run (a key and authorized parties are present)."""
        has_key = self.clerk_secret_key is not None or self.clerk_jwt_key is not None
        return has_key and bool(self.clerk_authorized_parties_list)

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * _MIB

    @property
    def max_request_body_bytes(self) -> int:
        """Upper bound for one upload request: every file at its limit plus 1 MiB of overhead."""
        return self.max_upload_size_bytes * self.max_files_per_upload + _MIB


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached)."""
    return Settings()