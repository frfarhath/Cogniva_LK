# backend/app/llm/groq_client.py
"""Groq chat completions (OpenAI-compatible HTTPS API).

Features:
- Configurable timeout and bounded retries.
- Retries only transient failures.
- Safe provider error diagnostics.
- Supports JSON Object Mode and strict JSON Schema mode.
- Never logs API keys, prompts, or raw response bodies.
"""

import logging
import random
import time
from collections.abc import Callable, Sequence

import httpx

from app.llm.base import (
    ChatMessage,
    LLMAuthError,
    LLMBadRequestError,
    LLMBadResponseError,
    LLMError,
    LLMRateLimitError,
    LLMResponse,
    LLMTimeoutError,
    LLMUnavailableError,
)

logger = logging.getLogger(__name__)

BACKOFF_BASE_SECONDS = 0.5
MAX_BACKOFF_SECONDS = 8.0
MAX_RETRY_AFTER_SECONDS = 10.0


def _error_for_status(status: int) -> LLMError:
    """Convert HTTP status codes into application-level LLM errors."""
    if status in (401, 403):
        return LLMAuthError()

    if status == 429:
        return LLMRateLimitError()

    if status >= 500 or status in (408, 409):
        return LLMUnavailableError()

    return LLMBadRequestError()


def _retry_after(response: httpx.Response) -> float | None:
    """Read and cap the provider's Retry-After header."""
    try:
        value = float(response.headers.get("retry-after", ""))
    except ValueError:
        return None

    return min(value, MAX_RETRY_AFTER_SECONDS) if value >= 0 else None


def _backoff(attempt: int) -> float:
    """Exponential backoff with a small random jitter."""
    return min(
        MAX_BACKOFF_SECONDS,
        BACKOFF_BASE_SECONDS * 2 ** (attempt - 1),
    ) + random.uniform(0, 0.25)


def _optional_int(value: object) -> int | None:
    return value if isinstance(value, int) else None


def _provider_error_metadata(
    response: httpx.Response,
) -> dict[str, str]:
    """Extract provider error details for debugging."""
    try:
        data = response.json()
    except ValueError:
        return {}

    if not isinstance(data, dict):
        return {}

    provider_error = data.get("error")

    if not isinstance(provider_error, dict):
        return {}

    metadata: dict[str, str] = {}

    for field in ("type", "code", "message"):
        value = provider_error.get(field)

        if isinstance(value, str) and value:
            metadata[f"provider_error_{field}"] = value[:300]

    return metadata


class GroqClient:
    """HTTP client for Groq's OpenAI-compatible chat completions API."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        timeout_seconds: float,
        max_retries: int,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._model = model
        self._max_retries = max_retries
        self._sleep = sleep

        self._client = httpx.Client(
            base_url=base_url.rstrip("/") + "/",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=httpx.Timeout(timeout_seconds),
            transport=transport,
        )

    @property
    def model_name(self) -> str:
        return self._model

    def close(self) -> None:
        self._client.close()

    def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool = False,
        json_schema: dict[str, object] | None = None,
    ) -> LLMResponse:
        """Send a chat completion request with bounded retries."""

        if json_mode and json_schema is not None:
            raise ValueError("json_mode and json_schema cannot both be supplied")

        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {
                    "role": message.role,
                    "content": message.content,
                }
                for message in messages
            ],
            "temperature": temperature,
            "max_completion_tokens": max_tokens,
        }

        # Reduce reasoning token usage for OpenAI GPT-OSS models.
        if self._model.startswith("openai/gpt-oss"):
            payload["reasoning_effort"] = "low"

        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": json_schema,
            }

        elif json_mode:
            payload["response_format"] = {
                "type": "json_object",
            }

        attempts = self._max_retries + 1

        for attempt in range(1, attempts + 1):
            delay: float | None = None
            status: int | None = None
            provider_metadata: dict[str, str] = {}

            try:
                response = self._client.post(
                    "chat/completions",
                    json=payload,
                )

            except httpx.TimeoutException:
                error: LLMError = LLMTimeoutError()

            except httpx.TransportError:
                error = LLMUnavailableError()

            else:
                if response.status_code == 200:
                    return self._parse(response)

                status = response.status_code
                error = _error_for_status(status)
                delay = _retry_after(response)
                provider_metadata = _provider_error_metadata(response)

            logger.warning(
                "llm_request_failed",
                extra={
                    "error": type(error).__name__,
                    "status": status,
                    "attempt": attempt,
                    "model": self._model,
                    **provider_metadata,
                },
            )

            if not error.retryable or attempt == attempts:
                raise error

            self._sleep(delay if delay is not None else _backoff(attempt))

        raise LLMUnavailableError()

    def _parse(self, response: httpx.Response) -> LLMResponse:
        """Parse and validate a successful chat completion response."""
        try:
            data = response.json()

            choice = data["choices"][0]
            text = choice["message"]["content"]
            usage = data.get("usage")

        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
        ):
            raise LLMBadResponseError() from None

        if not isinstance(text, str) or not text.strip():
            raise LLMBadResponseError()

        usage = usage if isinstance(usage, dict) else {}

        return LLMResponse(
            text=text,
            model=str(data.get("model") or self._model),
            prompt_tokens=_optional_int(usage.get("prompt_tokens")),
            completion_tokens=_optional_int(usage.get("completion_tokens")),
            finish_reason=(
                choice.get("finish_reason")
                if isinstance(choice, dict)
                else None
            ),
        )