# backend/app/llm/structured.py
"""Ask for JSON and validate it against a Pydantic model, with one repair attempt."""

import json
from collections.abc import Sequence
from typing import TypeVar

from pydantic import BaseModel

from app.llm.base import ChatMessage, LLMBadResponseError, LLMClient

T = TypeVar("T", bound=BaseModel)


def parse_json_object(text: str) -> dict:
    """Parse a JSON object, tolerating a Markdown code fence or text around it."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").removeprefix("json").strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found")
    value = json.loads(cleaned[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("not a JSON object")
    return value


def complete_structured(
    client: LLMClient,
    messages: Sequence[ChatMessage],
    model: type[T],
    *,
    max_tokens: int,
    temperature: float,
    max_attempts: int = 2,
) -> T:
    """Returns a validated instance, or raises LLMBadResponseError. Provider errors propagate."""
    conversation = list(messages)
    for attempt in range(1, max_attempts + 1):
        response = client.complete(
            conversation, max_tokens=max_tokens, temperature=temperature, json_mode=True
        )
        try:
            return model.model_validate(parse_json_object(response.text))
        except ValueError:  # JSONDecodeError and pydantic's ValidationError are both ValueErrors
            if attempt == max_attempts:
                raise LLMBadResponseError(
                    "The language model did not return valid structured output."
                ) from None
            conversation = [
                *messages,
                ChatMessage("assistant", response.text),
                ChatMessage(
                    "user",
                    "That reply was not valid JSON for the required format. "
                    "Reply again with only the JSON object.",
                ),
            ]
    raise LLMBadResponseError()  # unreachable