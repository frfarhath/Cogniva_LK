# backend/app/llm/factory.py
from app.core.config import Settings
from app.llm.base import LLMClient
from app.llm.groq_client import GroqClient


def build_llm(settings: Settings) -> LLMClient | None:
    """None when LLM_API_KEY or LLM_MODEL is missing: answering is then switched off."""
    if not settings.llm_configured:
        return None
    assert settings.llm_api_key is not None
    return GroqClient(
        api_key=settings.llm_api_key.get_secret_value(),
        model=settings.llm_model,
        base_url=settings.llm_base_url,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )