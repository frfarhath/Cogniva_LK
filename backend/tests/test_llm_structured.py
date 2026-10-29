# backend/tests/test_llm_structured.py
import pytest
from pydantic import BaseModel

from app.llm.base import ChatMessage, LLMBadResponseError
from app.llm.structured import complete_structured, parse_json_object
from tests.fake_llm import FakeLLM


class Reply(BaseModel):
    answer: str
    ok: bool = True


MESSAGES = [ChatMessage("user", "q")]


def run(llm):
    return complete_structured(llm, MESSAGES, Reply, max_tokens=50, temperature=0.0)


def test_valid_json_is_returned():
    assert run(FakeLLM(['{"answer": "x"}'])).answer == "x"


def test_code_fences_and_surrounding_text_are_tolerated():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object('Sure! {"a": 1} Hope that helps.') == {"a": 1}


def test_one_repair_attempt_is_made():
    llm = FakeLLM(["not json", '{"answer": "fixed"}'])
    assert run(llm).answer == "fixed"
    assert len(llm.calls) == 2
    assert llm.calls[1][-2].role == "assistant" and llm.calls[1][-1].role == "user"


def test_persistent_garbage_raises_after_two_attempts():
    llm = FakeLLM(['{"wrong": 1}'])
    with pytest.raises(LLMBadResponseError):
        run(llm)
    assert len(llm.calls) == 2


@pytest.mark.parametrize("text", ["", "[1, 2]", "{broken"])
def test_parse_json_object_rejects_non_objects(text):
    with pytest.raises(ValueError):
        parse_json_object(text)