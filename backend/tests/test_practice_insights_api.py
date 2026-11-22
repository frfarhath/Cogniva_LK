# backend/tests/test_practice_insights_api.py
"""Practice questions in chat (stored answer + source) and the document insights endpoint."""

import pytest

from tests.fake_llm import FakeLLM
from tests.test_documents import make_collection, upload_one
from tests.test_question_api import PAGES, mcq
from tests.test_question_api import reply as questions_reply
from tests.test_topic_pipeline import cells_genetics, upload_pdf

COLLECTIONS = "/api/v1/collections"
DOCUMENTS = "/api/v1/documents"
QUESTIONS = "/api/v1/questions"


def generate(client, headers, document_id, **payload):
    return client.post(
        f"{DOCUMENTS}/{document_id}/questions/generate",
        json={"kind": "mcq", "count": 1, **payload},
        headers=headers,
    )


@pytest.fixture
def setup(client_factory, alice):
    def build():
        client = client_factory(llm=FakeLLM([questions_reply(mcq())]), question_min_chunk_chars=50)
        collection_id = make_collection(client, alice)
        document_id = upload_one(client, alice, collection_id, pages=PAGES)
        question_id = generate(client, alice, document_id).json()["questions"][0]["id"]
        return client, collection_id, document_id, question_id

    return build


def test_practice_question_lands_in_chat_with_answer_and_source(setup, alice):
    client, _, document_id, question_id = setup()
    response = client.post(
        f"{DOCUMENTS}/{document_id}/chat/practice", json={"question_id": question_id}, headers=alice
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user_message"]["role"] == "user"
    assert body["user_message"]["content"] == "Which organelle produces energy for the cell?"
    answer = body["assistant_message"]
    assert answer["role"] == "assistant" and answer["status"] == "answered"
    assert "Mitochondria" in answer["content"] and "[S1]" in answer["content"]
    source = answer["sources"][0]
    assert (source["source_id"], source["page_number"], source["score"]) == ("S1", 1, None)
    assert source["document_filename"] == "notes.pdf" and "Mitochondria" in source["content"]

    history = client.get(f"{DOCUMENTS}/{document_id}/chat/history", headers=alice).json()
    assert [m["role"] for m in history["items"]] == ["user", "assistant"]


def test_practice_chat_is_owner_and_document_scoped(setup, alice, bob):
    client, collection_id, document_id, question_id = setup()
    url = f"{DOCUMENTS}/{document_id}/chat/practice"
    assert client.post(url, json={"question_id": question_id}, headers=bob).status_code == 404
    assert client.post(url, json={"question_id": question_id}).status_code == 401
    other = upload_one(
        client,
        alice,
        collection_id,
        name="b.pdf",
        pages=["Volcanoes erupt lava " * 5],
    )
    wrong = client.post(
        f"{DOCUMENTS}/{other}/chat/practice", json={"question_id": question_id}, headers=alice
    )
    assert wrong.status_code == 404
    assert (
        client.post(
            url,
            json={"question_id": question_id, "x": 1},
            headers=alice,
        ).status_code
        == 422
    )


def test_insights_report_topic_coverage_and_daily_activity(client_factory, alice, bob):
    question = mcq(
        "What is the basic unit of life?",
        options=["The cell", "The atom", "The planet", "The river"],
        explanation="The cell is the basic unit of life and every organism is made of cells.",
    )
    client = client_factory(llm=FakeLLM([questions_reply(question)]), question_min_chunk_chars=50)
    collection_id = make_collection(client, alice)
    document_id = upload_pdf(client, alice, collection_id, cells_genetics())
    question_id = generate(client, alice, document_id).json()["questions"][0]["id"]
    client.post(f"{QUESTIONS}/{question_id}/attempts", json={"selected_index": 0}, headers=alice)

    body = client.get(f"{DOCUMENTS}/{document_id}/insights", headers=alice).json()
    assert (body["topics_total"], body["topics_covered"]) == (2, 1)
    assert {t["topic_name"] for t in body["topics"]} == {"Cells", "Genetics"}
    assert sum(t["attempts"] for t in body["topics"]) == 1
    assert sum(t["questions_total"] for t in body["topics"]) == 1
    assert sorted(t["status"] for t in body["topics"]) == ["not_started", "on_track"]
    assert len(body["daily"]) == 14
    assert (body["daily"][-1]["attempts"], body["daily"][-1]["correct"]) == (1, 1)
    assert body["current_streak_days"] == 1

    assert client.get(f"{DOCUMENTS}/{document_id}/insights", headers=bob).status_code == 404
    assert client.get(f"{DOCUMENTS}/{document_id}/insights").status_code == 401