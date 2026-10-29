# backend/tests/fake_llm.py
"""A scripted LLM for tests: no network. Replies may be strings or exceptions to raise."""

from collections.abc import Sequence

from app.llm.base import ChatMessage, LLMResponse


class FakeLLM:
    def __init__(self, replies: Sequence[str | Exception], *, model_name: str = "fake-llm") -> None:
        self.replies = list(replies)
        self.calls: list[list[ChatMessage]] = []
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    def complete(self, messages, *, max_tokens, temperature, json_mode=False) -> LLMResponse:
        self.calls.append(list(messages))
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return LLMResponse(text=reply, model=self._model_name)

    def close(self) -> None:
        return None