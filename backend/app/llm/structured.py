# backend/app/llm/structured.py
"""Ask for schema-constrained JSON and validate it against a Pydantic model."""

import json
import re
from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel

from app.llm.base import ChatMessage, LLMBadResponseError, LLMClient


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


def _make_strict_schema(value: Any) -> Any:
    """Convert a Pydantic JSON Schema into Groq strict-mode-compatible form.

    Strict mode requires every object property to be required and every
    object to disallow additional properties.
    """

    if isinstance(value, list):
        return [_make_strict_schema(item) for item in value]

    if not isinstance(value, dict):
        return value

    # Titles and defaults are documentation/validation metadata, not needed
    # by the provider's constrained decoder.
    schema = {
        key: _make_strict_schema(item)
        for key, item in value.items()
        if key not in {"title", "default", "maxLength"}
    }

    if schema.get("type") == "object":
        properties = schema.get("properties")

        if isinstance(properties, dict):
            schema["required"] = list(properties.keys())

        schema["additionalProperties"] = False

    return schema


def _schema_for_model(model: type[BaseModel]) -> dict[str, object]:
    """Build the strict JSON Schema request expected by Groq."""

    name = re.sub(r"[^a-zA-Z0-9_-]", "_", model.__name__)[:64]

    if not name:
        name = "structured_response"

    schema = _make_strict_schema(model.model_json_schema())

    if not isinstance(schema, dict):
        raise TypeError("Pydantic did not produce a JSON object schema")

    return {
        "name": name,
        "strict": True,
        "schema": schema,
    }


def complete_structured[T: BaseModel](
    client: LLMClient,
    messages: Sequence[ChatMessage],
    model: type[T],
    *,
    max_tokens: int,
    temperature: float,
    max_attempts: int = 2,
) -> T:
    """Return a validated instance, or raise LLMBadResponseError.

    Provider errors propagate. Invalid successful responses get one repair
    attempt, while strict schema mode constrains the initial generation.
    """

    conversation = list(messages)
    json_schema = _schema_for_model(model)

    for attempt in range(1, max_attempts + 1):
        response = client.complete(
            conversation,
            max_tokens=max_tokens,
            temperature=temperature,
            json_schema=json_schema,
        )

        try:
            return model.model_validate(parse_json_object(response.text))

        except ValueError:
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