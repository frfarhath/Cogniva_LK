# backend/tests/test_settings_embeddings.py
"""Validation of the Phase 5 settings."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_KEYS = [
    "EMBEDDING_MODEL",
    "EMBEDDING_DEVICE",
    "EMBEDDING_BATCH_SIZE",
    "EMBEDDING_QUERY_PREFIX",
    "EMBEDDING_PASSAGE_PREFIX",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_defaults_require_an_explicit_model():
    settings = make()
    assert settings.embedding_model == ""
    assert (settings.embedding_device, settings.embedding_batch_size) == ("cpu", 32)


def test_model_name_is_trimmed_but_prefixes_are_kept_exactly():
    settings = make(
        embedding_model="  some/model  ", 
        embedding_query_prefix="query: ", 
        embedding_passage_prefix="passage: "
    )
    assert settings.embedding_model == "some/model"
    assert settings.embedding_query_prefix == "query: "
    assert settings.embedding_passage_prefix == "passage: "


@pytest.mark.parametrize("overrides", [{"embedding_batch_size": 0}, {"embedding_batch_size": 513}])
def test_out_of_range_batch_size_rejected(overrides):
    with pytest.raises(ValidationError):
        make(**overrides)