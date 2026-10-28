# backend/tests/test_settings_ingestion.py
"""Validation of the Phase 3 settings."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_KEYS = [
    "MAX_UPLOAD_SIZE_MB",
    "MAX_FILES_PER_UPLOAD",
    "MAX_PDF_PAGES",
    "EXTRACTION_TIMEOUT_SECONDS",
    "MAX_EXTRACTED_CHARS",
    "CHUNK_SIZE",
    "CHUNK_OVERLAP",
    "INGESTION_WORKERS",
    "CLERK_SECRET_KEY",
    "CLERK_JWT_KEY",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_defaults():
    settings = make()
    assert settings.max_upload_size_mb == 25
    assert settings.chunk_size == 1000
    assert settings.chunk_overlap == 150
    assert settings.max_upload_size_bytes == 25 * 1024 * 1024


def test_request_body_limit_covers_all_files_plus_overhead():
    settings = make(max_upload_size_mb=2, max_files_per_upload=3)
    assert settings.max_request_body_bytes == 3 * 2 * 1024 * 1024 + 1024 * 1024


def test_overlap_larger_than_half_of_chunk_size_rejected():
    with pytest.raises(ValidationError, match="CHUNK_OVERLAP"):
        make(chunk_size=400, chunk_overlap=250)
    assert make(chunk_size=400, chunk_overlap=200).chunk_overlap == 200


@pytest.mark.parametrize(
    "overrides",
    [
        {"chunk_size": 100},
        {"max_upload_size_mb": 0},
        {"max_files_per_upload": 0},
        {"ingestion_workers": 0},
        {"extraction_timeout_seconds": 1},
    ],
)
def test_out_of_range_values_rejected(overrides):
    with pytest.raises(ValidationError):
        make(**overrides)


def test_non_ascii_clerk_key_rejected():
    with pytest.raises(ValidationError, match="non-ASCII"):
        make(clerk_secret_key="sk_test_abc\u2026xyz")