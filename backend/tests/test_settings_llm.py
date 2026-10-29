# backend/tests/test_settings_llm.py
import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_KEYS = ["LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL", "LLM_MAX_RETRIES", "EVIDENCE_MIN_SCORE"]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_llm_is_off_until_key_and_model_are_set():
    assert make().llm_configured is False
    assert make(llm_api_key="gsk_x").llm_configured is False
    assert make(llm_model="some-model").llm_configured is False
    assert make(llm_api_key="gsk_x", llm_model="some-model").llm_configured is True


def test_blank_key_means_not_set_and_the_key_is_not_in_repr():
    assert make(llm_api_key="  ").llm_api_key is None
    assert "gsk_supersecret" not in repr(make(llm_api_key="gsk_supersecret"))


def test_non_ascii_key_and_bad_base_url_are_rejected():
    with pytest.raises(ValidationError, match="non-ASCII"):
        make(llm_api_key="gsk_abc\u2026")
    with pytest.raises(ValidationError):
        make(llm_base_url="api.groq.com")
    assert make(llm_base_url="https://x.test/v1/").llm_base_url == "https://x.test/v1"


@pytest.mark.parametrize(
    "overrides",
    [{"llm_max_retries": 6}, 
     {"llm_timeout_seconds": 0}, 
     {"evidence_min_score": 2}, 
     {"llm_provider": "other"}],
)
def test_out_of_range_values_are_rejected(overrides):
    with pytest.raises(ValidationError):
        make(**overrides)