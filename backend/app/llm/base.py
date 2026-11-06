# backend/app/llm/base.py
"""The LLM interface. The rest of the app depends on this, never on a provider."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol


class LLMError(Exception):
    """Base class. Messages are safe to show: they never contain prompts,
    keys or response bodies.
    """

    retryable = False
    default_message = "The language model request failed."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.default_message)


class LLMTimeoutError(LLMError):
    retryable = True
    default_message = "The language model took too long to respond."


class LLMRateLimitError(LLMError):
    retryable = True
    default_message = "The language model is rate limited. Try again shortly."


class LLMUnavailableError(LLMError):
    retryable = True
    default_message = "The language model service is unavailable."


class LLMAuthError(LLMError):
    default_message = "The language model rejected the server's credentials."


class LLMBadRequestError(LLMError):
    default_message = "The language model rejected the request."


class LLMBadResponseError(LLMError):
    default_message = "The language model returned an unusable response."


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class LLMResponse:
    text: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    finish_reason: str | None = None


class LLMClient(Protocol):
    @property
    def model_name(self) -> str: ...

    def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool = False,
        json_schema: dict[str, object] | None = None,
    ) -> LLMResponse:
        """One chat completion. Raises an LLMError subclass on failure.

        json_mode requests basic JSON output.
        json_schema requests schema-constrained JSON output.
        These two options are mutually exclusive.
        """
        ...

    def close(self) -> None: ...