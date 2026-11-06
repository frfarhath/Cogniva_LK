# backend/tests/test_llm_groq.py
"""The Groq client against a mocked HTTP transport: retries, errors and secrecy."""

import json

import httpx
import pytest

from app.llm.base import (
    ChatMessage,
    LLMAuthError,
    LLMBadRequestError,
    LLMBadResponseError,
    LLMRateLimitError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from app.llm.groq_client import GroqClient

KEY = "gsk_testsecretvalue"
MESSAGES = [ChatMessage("system", "be brief"), ChatMessage("user", "hello")]
OK = {
    "model": "m1",
    "choices": [{"message": {"content": "hi there"}, "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 5, "completion_tokens": 2},
}


def make(handler, *, max_retries=2):
    sleeps: list[float] = []
    client = GroqClient(
        api_key=KEY,
        model="m1",
        base_url="https://api.example.test/openai/v1",
        timeout_seconds=5,
        max_retries=max_retries,
        transport=httpx.MockTransport(handler),
        sleep=sleeps.append,
    )
    return client, sleeps


def call(client, **kwargs):
    return client.complete(MESSAGES, max_tokens=50, temperature=0.0, **kwargs)


def test_success_sends_the_expected_request_and_parses_the_reply():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=OK)

    client, sleeps = make(handler)
    reply = call(client, json_mode=True)

    assert reply.text == "hi there" and reply.model == "m1"
    assert (reply.prompt_tokens, reply.completion_tokens, reply.finish_reason) == (5, 2, "stop")
    assert seen["url"] == "https://api.example.test/openai/v1/chat/completions"
    assert seen["auth"] == f"Bearer {KEY}"
    assert seen["body"]["response_format"] == {"type": "json_object"}
    assert seen["body"]["messages"][1] == {"role": "user", "content": "hello"}
    assert seen["body"]["max_completion_tokens"] == 50
    assert sleeps == []


def test_rate_limit_is_retried_and_retry_after_is_honoured():
    replies = iter(
    [
        httpx.Response(429, headers={"retry-after": "2"}),
        httpx.Response(200, json=OK),
    ]
    )
    client, sleeps = make(lambda request: next(replies))
    assert call(client).text == "hi there"
    assert sleeps == [2.0]


def test_retry_after_is_capped():
    replies = iter(
    [
        httpx.Response(429, headers={"retry-after": "999"}),
        httpx.Response(200, json=OK),
    ]
    )
    client, sleeps = make(lambda request: next(replies))
    call(client)
    assert sleeps == [10.0]


def test_server_errors_exhaust_the_retry_budget():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503, text="prompt echo secret")

    client, sleeps = make(handler, max_retries=2)
    with pytest.raises(LLMUnavailableError) as caught:
        call(client)
    assert len(calls) == 3 and len(sleeps) == 2
    assert "secret" not in str(caught.value)


def test_exhausted_rate_limit_raises_rate_limit_error():
    client, _ = make(lambda request: httpx.Response(429), max_retries=1)
    with pytest.raises(LLMRateLimitError):
        call(client)


def test_timeouts_are_retried_then_reported():
    calls = []

    def handler(request):
        calls.append(1)
        raise httpx.ReadTimeout("slow", request=request)

    client, sleeps = make(handler, max_retries=1)
    with pytest.raises(LLMTimeoutError):
        call(client)
    assert len(calls) == 2 and len(sleeps) == 1


def test_connection_errors_are_unavailable():
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    client, _ = make(handler, max_retries=0)
    with pytest.raises(LLMUnavailableError):
        call(client)


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, LLMAuthError),
        (403, LLMAuthError),
        (400, LLMBadRequestError),
        (404, LLMBadRequestError),
    ],
)

def test_client_errors_are_not_retried_and_never_leak_the_key(status, error):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(status, text=f"bad key {KEY}")

    client, sleeps = make(handler)
    with pytest.raises(error) as caught:
        call(client)
    assert len(calls) == 1 and sleeps == []
    assert KEY not in str(caught.value)


@pytest.mark.parametrize(
    "body",
    [
        {"choices": []},
        {"choices": [{"message": {}}]},
        {"choices": [{"message": {"content": "  "}}]},
        {"nothing": True},
        ["not", "a", "dict"],
    ],
)
def test_malformed_success_responses_are_rejected(body):
    client, _ = make(lambda request: httpx.Response(200, json=body))
    with pytest.raises(LLMBadResponseError):
        call(client)


def test_non_json_success_body_is_rejected():
    client, _ = make(lambda request: httpx.Response(200, text="<html>"))
    with pytest.raises(LLMBadResponseError):
        call(client)

def test_strict_json_schema_sends_expected_request():
    schema = {
        "name": "box",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "value": {"type": "integer"},
            },
            "required": ["value"],
            "additionalProperties": False,
        },
    }

    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=OK)

    client, _ = make(handler)

    reply = call(client, json_schema=schema)

    assert reply.text == "hi there"
    assert seen["body"]["response_format"] == {
        "type": "json_schema",
        "json_schema": schema,
    }


def test_json_mode_and_json_schema_cannot_be_combined():
    client, _ = make(lambda request: httpx.Response(200, json=OK))

    with pytest.raises(ValueError):
        call(
            client,
            json_mode=True,
            json_schema={
                "name": "box",
                "strict": True,
                "schema": {},
            },
        )