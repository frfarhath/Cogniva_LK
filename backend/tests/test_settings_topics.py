# backend/tests/test_settings_topics.py
"""Validation of the Phase 4 settings."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_KEYS = [
    "TOPIC_OUTLINE_MIN_ENTRIES",
    "TOPIC_MAX_LEVEL",
    "TOPIC_MIN_NAME_CHARS",
    "TOPIC_MAX_NAME_CHARS",
    "TOPIC_MAX_SECTIONS",
    "TOPIC_HEADING_SIZE_RATIO",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_defaults():
    settings = make()
    assert settings.topic_outline_min_entries == 3
    assert settings.topic_max_level == 2
    assert settings.topic_min_name_chars == 3
    assert settings.topic_max_name_chars == 120
    assert settings.topic_max_sections == 300
    assert settings.topic_heading_size_ratio == 1.15


@pytest.mark.parametrize(
    "overrides",
    [
        {"topic_max_level": 0},
        {"topic_outline_min_entries": 0},
        {"topic_max_name_chars": 10},
        {"topic_max_sections": 5},
        {"topic_heading_size_ratio": 1.0},
    ],
)
def test_out_of_range_values_rejected(overrides):
    with pytest.raises(ValidationError):
        make(**overrides)