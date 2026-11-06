# backend/tests/test_llm_structured.py

import pytest
from pydantic import BaseModel

from app.llm.base import LLMBadResponseError, LLMRateLimitError
from app.llm.structured import (
    _schema_for_model,
    complete_structured,
    parse_json_object,
)
from app.services.answering import GroundedAnswer
from tests.fake_llm import FakeLLM


class Box(BaseModel):
    value: int


def run(llm: FakeLLM) -> Box:
    return complete_structured(llm, [], Box, max_tokens=50, temperature=0.0)


@pytest.mark.parametrize(
    "text",
    ['{"a": 1}', '```json\n{"a": 1}\n```', 'Sure! {"a": 1} Hope that helps.'],
)
def test_parse_tolerates_fences_and_surrounding_text(text):
    assert parse_json_object(text) == {"a": 1}


@pytest.mark.parametrize("text", ["no json here", "[1, 2]", "{broken"])
def test_parse_rejects_non_objects(text):
    with pytest.raises(ValueError):
        parse_json_object(text)


def test_valid_reply_needs_one_call():
    llm = FakeLLM(['{"value": 7}'])
    assert run(llm).value == 7
    assert len(llm.calls) == 1


def test_one_repair_attempt_fixes_a_bad_reply():
    llm = FakeLLM(["nope", '{"value": 2}'])
    assert run(llm).value == 2
    assert len(llm.calls) == 2
    assert "not valid JSON" in llm.calls[1][-1].content
    assert llm.calls[1][-2].content == "nope"


def test_schema_violations_are_repaired_too():
    llm = FakeLLM(['{"value": "x"}', '{"value": 3}'])
    assert run(llm).value == 3


def test_two_bad_replies_raise_a_bad_response_error():
    llm = FakeLLM(["nope"])
    with pytest.raises(LLMBadResponseError):
        run(llm)
    assert len(llm.calls) == 2


def test_provider_errors_are_not_swallowed():
    llm = FakeLLM([LLMRateLimitError()])
    with pytest.raises(LLMRateLimitError):
        run(llm)
    assert len(llm.calls) == 1

def test_structured_request_uses_strict_schema():
    llm = FakeLLM(['{"value": 7}'])

    assert run(llm).value == 7

    schema = llm.json_schemas[0]

    assert schema is not None
    assert schema["name"] == "Box"
    assert schema["strict"] is True
    assert schema["schema"]["type"] == "object"
    assert schema["schema"]["required"] == ["value"]
    assert schema["schema"]["additionalProperties"] is False
    assert llm.json_modes == [False]


def test_grounded_answer_schema_requires_both_fields():
   

    schema = _schema_for_model(GroundedAnswer)["schema"]

    assert schema["required"] == ["answer", "insufficient_evidence"]
    assert schema["additionalProperties"] is False