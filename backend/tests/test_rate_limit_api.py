# backend/tests/test_rate_limit_api.py
"""The per-user limit on the endpoints that call the language model."""

from tests.fake_llm import FakeLLM
from tests.test_documents import make_collection

COLLECTIONS = "/api/v1/collections"


def test_llm_endpoints_are_limited_per_user(client_factory, alice, bob):
    client = client_factory(llm=FakeLLM(["{}"]), llm_rate_limit_per_minute=2)
    alices = make_collection(client, alice)
    bobs = make_collection(client, bob)

    def ask(collection_id, headers):
        return client.post(
            f"{COLLECTIONS}/{collection_id}/answer", json={"question": "cells"}, headers=headers
        )

    # No embedder is configured, so allowed calls end in 503; the third is stopped first.
    assert [ask(alices, alice).status_code for _ in range(2)] == [503, 503]
    blocked = ask(alices, alice)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert int(blocked.headers["Retry-After"]) >= 1

    assert ask(bobs, bob).status_code == 503  # another user has their own budget
    generated = client.post(f"{COLLECTIONS}/{alices}/questions/generate", json={}, headers=alice)
    assert generated.status_code == 429  # the budget is shared by answer and generate


def test_limit_zero_switches_limiting_off(client_factory, alice):
    client = client_factory(llm=FakeLLM(["{}"]), llm_rate_limit_per_minute=0)
    collection_id = make_collection(client, alice)
    codes = {
        client.post(
            f"{COLLECTIONS}/{collection_id}/answer", json={"question": "x"}, headers=alice
        ).status_code
        for _ in range(5)
    }
    assert codes == {503}
