# backend/tests/test_study_api.py
"""Document-level quizzes, topic linking, near-duplicates, reset and the dashboard."""

import json

import pytest

from tests.fake_embedder import HashingEmbedder
from tests.fake_llm import FakeLLM
from tests.test_documents import make_collection, upload_one
from tests.test_question_api import PAGES, mcq
from tests.test_question_api import reply as questions_reply
from tests.test_topic_api import topic_ids
from tests.test_topic_pipeline import cells_genetics, upload_pdf

COLLECTIONS = "/api/v1/collections"
DOCUMENTS = "/api/v1/documents"
QUESTIONS = "/api/v1/questions"
MITO = "Mitochondria produce energy for the cell."


def chat_reply() -> str:
    return json.dumps({"answer": f"{MITO[:-1]} [S1].", "insufficient_evidence": False})


def generate(client, headers, document_id, **payload):
    return client.post(
        f"{DOCUMENTS}/{document_id}/questions/generate", json=payload, headers=headers
    )


@pytest.fixture
def setup(client_factory, alice):
    def build(replies, pages=None):
        client = client_factory(
            embedder=HashingEmbedder(),
            llm=FakeLLM(replies),
            question_min_chunk_chars=50,
            evidence_min_score=0.3,
        )
        collection_id = make_collection(client, alice)
        document_id = upload_one(client, alice, collection_id, pages=pages or PAGES)
        return client, collection_id, document_id

    return build


def test_questions_can_be_generated_for_one_document(setup, alice):
    client, collection_id, document_id = setup([questions_reply(mcq())])
    response = generate(client, alice, document_id, count=1)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["created"] == 1 and body["questions"][0]["source"]["document_id"] == document_id
    listed = client.get(
        f"{COLLECTIONS}/{collection_id}/questions",
        params={"document_id": document_id},
        headers=alice,
    )
    assert listed.json()["total"] == 1


def test_a_light_rewording_of_an_existing_question_is_skipped(setup, alice):
    first = mcq()
    reworded = mcq("Which organelle produces the energy for the cell?")
    client, _, document_id = setup([questions_reply(first), questions_reply(reworded)])
    assert generate(client, alice, document_id, count=1).json()["created"] == 1

    again = generate(client, alice, document_id, count=1)
    assert again.status_code == 200
    assert (again.json()["created"], again.json()["skipped_duplicates"]) == (0, 1)


def test_the_model_is_told_which_questions_already_exist(setup, alice):
    client, _, document_id = setup([questions_reply(mcq())])
    llm = client.app.state.llm
    generate(client, alice, document_id, count=1)
    generate(client, alice, document_id, count=1)
    assert "Which organelle produces energy for the cell?" in llm.calls[1][1].content
    assert "already exist" not in llm.calls[0][1].content


def test_reset_lets_the_document_be_quizzed_afresh(setup, alice):
    client, collection_id, document_id = setup([questions_reply(mcq())])
    question_id = generate(client, alice, document_id, count=1).json()["questions"][0]["id"]
    client.post(f"{QUESTIONS}/{question_id}/attempts", json={"selected_index": 0}, headers=alice)

    assert client.delete(f"{DOCUMENTS}/{document_id}/questions", headers=alice).status_code == 204
    listed = client.get(f"{COLLECTIONS}/{collection_id}/questions", headers=alice).json()
    assert listed["total"] == 0
    progress = client.get(f"{COLLECTIONS}/{collection_id}/progress", headers=alice).json()
    assert progress["attempts"] == 0
    assert generate(client, alice, document_id, count=1).status_code == 201


def test_each_question_is_linked_to_the_topic_of_its_page(client_factory, alice):
    llm = FakeLLM([questions_reply(_grounded_mcq())])
    client = client_factory(llm=llm, question_min_chunk_chars=50)
    collection_id = make_collection(client, alice)
    document_id = upload_pdf(client, alice, collection_id, cells_genetics())
    ids = topic_ids(client, alice, collection_id)

    body = generate(client, alice, document_id, count=1).json()
    question = body["questions"][0]
    expected = {1: "Cells", 2: "Cells", 3: "Genetics"}[question["source"]["page_number"]]
    assert question["topic_id"] == ids[expected]


def _grounded_mcq():
    return mcq(
        "What is the basic unit of life?",
        options=["The cell", "The atom", "The planet", "The river"],
        explanation="The cell is the basic unit of life and every organism is made of cells.",
    )


def test_dashboard_numbers_for_a_document_and_its_collection(setup, alice):
    client, collection_id, document_id = setup([chat_reply(), questions_reply(mcq())])
    assert client.post(
        f"{DOCUMENTS}/{document_id}/chat/ask", json={"question": MITO}, headers=alice
    ).status_code == 201
    question_id = generate(client, alice, document_id, count=1).json()["questions"][0]["id"]
    client.post(f"{QUESTIONS}/{question_id}/attempts", json={"selected_index": 0}, headers=alice)
    client.post(f"{QUESTIONS}/{question_id}/attempts", json={"selected_index": 2}, headers=alice)

    stats = client.get(f"{DOCUMENTS}/{document_id}/stats", headers=alice).json()
    assert stats["status"] == "ready" and stats["chunk_count"] >= 1
    assert (stats["messages"], stats["questions_total"], stats["mcq_questions"]) == (1, 1, 1)
    assert (stats["attempts"], stats["correct"], stats["accuracy"]) == (2, 1, 0.5)
    assert stats["questions_attempted"] == 1

    overall = client.get(f"{COLLECTIONS}/{collection_id}/stats", headers=alice).json()
    assert (overall["documents"], overall["ready_documents"], overall["messages"]) == (1, 1, 1)
    assert (overall["questions_total"], overall["attempts"], overall["accuracy"]) == (1, 2, 0.5)
    assert overall["per_document"][0]["document_id"] == document_id


def test_empty_collection_stats_are_zero(client, alice):
    collection_id = make_collection(client, alice)
    overall = client.get(f"{COLLECTIONS}/{collection_id}/stats", headers=alice).json()
    assert (overall["documents"], overall["accuracy"]) == (0, 0.0)
    assert overall["per_document"] == []


def test_other_users_cannot_use_the_study_endpoints(setup, alice, bob):
    client, collection_id, document_id = setup([questions_reply(mcq())])
    probes = [
        generate(client, bob, document_id, count=1),
        client.delete(f"{DOCUMENTS}/{document_id}/questions", headers=bob),
        client.get(f"{DOCUMENTS}/{document_id}/stats", headers=bob),
        client.get(f"{COLLECTIONS}/{collection_id}/stats", headers=bob),
    ]
    assert [r.status_code for r in probes] == [404] * len(probes)
    assert client.get(f"{DOCUMENTS}/{document_id}/stats").status_code == 401
    assert generate(client, alice, document_id, kind="essay").status_code == 422
