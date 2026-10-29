# backend/tests/test_settings_questions.py
import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_KEYS = ["QUESTION_MIN_CHUNK_CHARS", "QUESTION_MAX_CONTEXT_CHARS"]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_defaults():
    settings = make()
    assert (settings.question_min_chunk_chars, settings.question_max_context_chars) == (200, 8000)


@pytest.mark.parametrize(
    "overrides", [{"question_min_chunk_chars": 49}, {"question_max_context_chars": 499}]
)
def test_out_of_range_values_rejected(overrides):
    with pytest.raises(ValidationError):
        make(**overrides)