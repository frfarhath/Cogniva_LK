# backend/tests/test_chat_api.py
"""Document chat end to end (hashing embedder + scripted LLM, no network)."""

import json
import uuid

import pytest

from app.llm.base import LLMTimeoutError
from tests.fake_embedder import HashingEmbedder
from tests.fake_llm import FakeLLM
from tests.test_documents import make_collection, upload_one

COLLECTIONS = "/api/v1/collections"
DOCUMENTS = "/api/v1/documents"
MITO = "Mitochondria produce energy for the cell."
LAVA = "Volcanoes erupt molten lava."
GOOD = "Mitochondria produce energy for the cell [S1]."


def reply(answer: str, insufficient: bool = False) -> str:
    return json.dumps({"answer": answer, "insufficient_evidence": insufficient})


@pytest.fixture
def setup(client_factory, alice):
    def build(replies, **overrides):
        llm = FakeLLM(replies)
        client = client_factory(
            embedder=HashingEmbedder(), llm=llm, evidence_min_score=0.5, **overrides
        )
        collection_id = make_collection(client, alice)
        document_id = upload_one(client, alice, collection_id)
        return client, llm, collection_id, document_id

    return build


def ask(client, headers, document_id, question=MITO, **extra):
    return client.post(
        f"{DOCUMENTS}/{document_id}/chat/ask",
        json={"question": question, **extra},
        headers=headers,
    )


def history(client, headers, document_id, **params):
    response = client.get(
        f"{DOCUMENTS}/{document_id}/chat/history", params=params, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_ask_saves_the_exchange_with_cited_sources(setup, alice):
    client, _, _, document_id = setup([reply(GOOD)])
    response = ask(client, alice, document_id, top_k=2)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user_message"]["role"] == "user" and body["user_message"]["content"] == MITO
    answer = body["assistant_message"]
    assert (answer["role"], answer["status"], answer["content"]) == ("assistant", "answered", GOOD)
    assert answer["sources"][0]["source_id"] == "S1"
    assert (answer["sources"][0]["page_number"], answer["sources"][0]["document_id"]) == (
        1,
        document_id,
    )
    assert answer["verification"]["citations_valid"] and answer["verification"]["faithful"]
    assert answer["top_score"] > 0.5 and answer["model"] == "fake-llm"

    saved = history(client, alice, document_id)
    assert saved["total"] == 2
    assert [m["role"] for m in saved["items"]] == ["user", "assistant"]
    assert saved["items"][1]["id"] == answer["id"]


def test_chat_is_limited_to_its_own_document(setup, alice):
    client, llm, collection_id, _ = setup([reply(GOOD)])
    other = upload_one(client, alice, collection_id, name="geo.pdf", pages=[LAVA])

    body = ask(client, alice, other, question=MITO).json()
    assert body["assistant_message"]["status"] == "insufficient_evidence"
    assert body["assistant_message"]["sources"] == []
    assert llm.calls == []


def test_answer_endpoint_can_be_limited_to_one_document(setup, alice):
    client, llm, collection_id, _ = setup([reply(GOOD)])
    other = upload_one(client, alice, collection_id, name="geo.pdf", pages=[LAVA])
    response = client.post(
        f"{COLLECTIONS}/{collection_id}/answer",
        json={"question": MITO, "document_id": other},
        headers=alice,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_evidence" and llm.calls == []


def test_follow_up_gets_earlier_turns_without_citation_markers(setup, alice):
    client, llm, _, document_id = setup([reply(GOOD)])
    ask(client, alice, document_id)
    ask(client, alice, document_id, question="Mitochondria produce what?")

    prompt = llm.calls[1][1].content
    assert "Earlier conversation" in prompt
    assert f"User: {MITO}" in prompt
    assert "Assistant: Mitochondria produce energy for the cell." in prompt
    assert "[S1]" not in prompt.split("Sources:")[0]
    assert "never be cited" in llm.calls[1][0].content


def test_failed_model_call_saves_nothing(setup, alice):
    client, _, _, document_id = setup([LLMTimeoutError()])
    assert ask(client, alice, document_id).status_code == 504
    assert history(client, alice, document_id)["total"] == 0


def test_clear_removes_the_conversation(setup, alice):
    client, _, _, document_id = setup([reply(GOOD)])
    ask(client, alice, document_id)
    url = f"{DOCUMENTS}/{document_id}/chat/messages"
    assert client.delete(url, headers=alice).status_code == 204
    assert history(client, alice, document_id)["total"] == 0


def test_edit_replaces_the_question_and_everything_after_it(setup, alice):
    client, _, _, document_id = setup([reply(GOOD), reply(GOOD), reply(GOOD)])
    first = ask(client, alice, document_id).json()
    ask(client, alice, document_id, question="Mitochondria produce what energy?")
    assert history(client, alice, document_id)["total"] == 4

    edited = client.put(
        f"{DOCUMENTS}/{document_id}/chat/messages/{first['user_message']['id']}",
        json={"question": "Which organelle produces energy for the cell?"},
        headers=alice,
    )
    assert edited.status_code == 200, edited.text
    saved = history(client, alice, document_id)
    assert saved["total"] == 2
    assert saved["items"][0]["content"] == "Which organelle produces energy for the cell?"
    assert saved["items"][0]["id"] != first["user_message"]["id"]


def test_only_your_own_questions_can_be_edited(setup, alice):
    client, _, _, document_id = setup([reply(GOOD)])
    answer_id = ask(client, alice, document_id).json()["assistant_message"]["id"]
    url = f"{DOCUMENTS}/{document_id}/chat/messages"
    wrong_role = client.put(f"{url}/{answer_id}", json={"question": "again"}, headers=alice)
    assert wrong_role.status_code == 400
    assert wrong_role.json()["error"]["code"] == "invalid_chat_message"
    unknown = client.put(f"{url}/{uuid.uuid4()}", json={"question": "again"}, headers=alice)
    assert unknown.status_code == 404
    assert history(client, alice, document_id)["total"] == 2


def test_a_document_that_is_still_processing_cannot_be_chatted_with(client_factory, alice):
    client = client_factory(inline=False, embedder=HashingEmbedder(), llm=FakeLLM([reply(GOOD)]))
    document_id = upload_one(client, alice, make_collection(client, alice))
    response = ask(client, alice, document_id)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "document_not_ready"


def test_history_is_removed_with_the_document(setup, alice):
    client, _, _, document_id = setup([reply(GOOD)])
    ask(client, alice, document_id)
    assert client.delete(f"{DOCUMENTS}/{document_id}", headers=alice).status_code == 204
    assert client.get(f"{DOCUMENTS}/{document_id}/chat/history", headers=alice).status_code == 404


def test_other_users_and_anonymous_callers_are_refused(setup, alice, bob):
    client, llm, _, document_id = setup([reply(GOOD)])
    message_id = ask(client, alice, document_id).json()["user_message"]["id"]
    calls = len(llm.calls)
    url = f"{DOCUMENTS}/{document_id}/chat"

    probes = [
        ask(client, bob, document_id),
        client.get(f"{url}/history", headers=bob),
        client.delete(f"{url}/messages", headers=bob),
        client.put(f"{url}/messages/{message_id}", json={"question": "x"}, headers=bob),
    ]
    assert [r.status_code for r in probes] == [404] * len(probes)
    assert len(llm.calls) == calls and history(client, alice, document_id)["total"] == 2
    assert client.post(f"{url}/ask", json={"question": "x"}).status_code == 401
    assert client.get(f"{url}/history").status_code == 401


@pytest.mark.parametrize(
    "payload", [{}, {"question": ""}, {"question": "ok", "top_k": 11}, {"question": "ok", "x": 1}]
)
def test_invalid_payloads_are_rejected(setup, alice, payload):
    client, llm, _, document_id = setup([reply(GOOD)])
    response = client.post(f"{DOCUMENTS}/{document_id}/chat/ask", json=payload, headers=alice)
    assert response.status_code == 422 and llm.calls == []
