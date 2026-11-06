# backend/tests/test_question_api.py
"""Question generation end to end (scripted LLM; no embedder, no network).

Every test uses one single-chunk document so the only source is S1 and the outcome does not
depend on the random chunk order.
"""

import json
import uuid

import pytest

from app.llm.base import LLMRateLimitError, LLMTimeoutError
from tests.fake_llm import FakeLLM
from tests.test_documents import make_collection, upload_one

COLLECTIONS = "/api/v1/collections"
QUESTIONS = "/api/v1/questions"
DOCUMENTS = "/api/v1/documents"
PAGES = [
    "Mitochondria produce energy for the cell through a process called cellular "
    "respiration. They are often called the powerhouse of the cell."
]
EXPLANATION = "Mitochondria produce energy for the cell through cellular respiration."


def mcq(question="Which organelle produces energy for the cell?", **overrides):
    item = {
        "source_id": "S1",
        "question": question,
        "options": ["Mitochondria", "Ribosome", "Nucleus", "Vacuole"],
        "correct_index": 0,
        "explanation": EXPLANATION,
    }
    item.update(overrides)
    return item


def short(question="What process do mitochondria use to produce energy?", **overrides):
    item = {
        "source_id": "S1",
        "question": question,
        "answer": "Cellular respiration",
        "explanation": "Mitochondria produce energy through a process called cellular respiration.",
    }
    item.update(overrides)
    return item


def reply(*items) -> str:
    return json.dumps({"questions": list(items)})


@pytest.fixture
def setup(client_factory, alice):
    def build(replies, pages=None, **overrides):
        llm = FakeLLM(replies)

        client_options = {"question_min_chunk_chars": 50}
        client_options.update(overrides)

        client = client_factory(llm=llm, **client_options)
        collection_id = make_collection(client, alice)
        document_id = upload_one(client, alice, collection_id, pages=pages or PAGES)
        return client, llm, collection_id, document_id

    return build


def generate(client, headers, collection_id, **payload):
    return client.post(
        f"{COLLECTIONS}/{collection_id}/questions/generate", json=payload, headers=headers
    )


def list_questions(client, headers, collection_id, **params):
    response = client.get(
        f"{COLLECTIONS}/{collection_id}/questions", params=params, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


# ---- Generation ----


def test_grounded_mcq_is_stored_with_provenance(setup, alice):
    client, llm, collection_id, document_id = setup([reply(mcq())])
    response = generate(client, alice, collection_id)

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["requested"], body["created"], body["rejected"]) == (5, 1, 0)
    assert body["skipped_duplicates"] == 0 and body["model"] == "fake-llm"
    question = body["questions"][0]
    assert question["kind"] == "mcq" and len(question["options"]) == 4
    assert question["source"] == {
        "document_id": document_id,
        "document_filename": "notes.pdf",
        "page_number": 1,
    }
    assert "correct_index" not in question and "explanation" not in question
    assert "answer" not in question

    system, user = llm.calls[0]
    assert "ONLY" in system.content
    assert '<source id="S1" file="notes.pdf" page="1">' in user.content
    assert "Write 10 multiple-choice questions." in user.content

    answer = client.get(f"{QUESTIONS}/{question['id']}/answer", headers=alice).json()
    assert (answer["correct_index"], answer["answer"]) == (0, "Mitochondria")
    assert answer["explanation"] == EXPLANATION
    assert answer["source"]["page_number"] == 1 and answer["source"]["chunk_id"]
    assert "Mitochondria" in answer["source"]["excerpt"]


def test_short_answer_questions_have_no_options(setup, alice):
    client, _, collection_id, _ = setup([reply(short())])
    body = generate(client, alice, collection_id, kind="short_answer", count=1).json()
    question = body["questions"][0]
    assert question["kind"] == "short_answer" and question["options"] is None
    answer = client.get(f"{QUESTIONS}/{question['id']}/answer", headers=alice).json()
    assert answer["correct_index"] is None and answer["answer"] == "Cellular respiration"


def test_invalid_and_ungrounded_questions_are_rejected_individually(setup, alice):
    items = [
        mcq(source_id="S9"),
        mcq("Why did the cells dance?", 
            explanation="Mitochondria were discovered on Mars in 1950."),
        mcq(),
    ]
    client, _, collection_id, _ = setup([reply(*items)])
    body = generate(client, alice, collection_id).json()
    assert (body["created"], body["rejected"]) == (1, 2)
    assert list_questions(client, alice, collection_id)["total"] == 1


def test_duplicates_are_skipped_within_a_batch_and_across_requests(setup, alice):
    items = [mcq(), mcq("which organelle produces energy for the cell")]
    client, _, collection_id, _ = setup([reply(*items)])

    first = generate(client, alice, collection_id)
    assert first.status_code == 201
    assert (first.json()["created"], first.json()["skipped_duplicates"]) == (1, 1)

    second = generate(client, alice, collection_id)
    assert second.status_code == 200
    assert (second.json()["created"], second.json()["skipped_duplicates"]) == (0, 2)
    assert list_questions(client, alice, collection_id)["total"] == 1


def test_at_most_count_questions_are_stored(setup, alice):
    items = [mcq(), mcq("What do mitochondria produce for the cell?")]
    client, _, collection_id, _ = setup([reply(*items)])
    body = generate(client, alice, collection_id, count=1).json()
    assert body["created"] == 1
    assert list_questions(client, alice, collection_id)["total"] == 1


# ---- Errors and configuration ----


def test_unusable_model_output_is_a_503_after_one_repair(setup, alice):
    client, llm, collection_id, _ = setup(["not json"])
    response = generate(client, alice, collection_id)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"
    assert len(llm.calls) == 2


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [(LLMTimeoutError(), 504, "llm_timeout"), (LLMRateLimitError(), 429, "llm_rate_limited")],
)
def test_provider_errors_map_to_safe_api_errors(setup, alice, error, status, code):
    client, _, collection_id, _ = setup([error])
    response = generate(client, alice, collection_id)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_generation_reports_missing_llm_configuration(client_factory, alice):
    client = client_factory()
    collection_id = make_collection(client, alice)
    response = generate(client, alice, collection_id)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_not_configured"


def test_no_processed_text_is_a_409_and_the_llm_is_not_called(client_factory, alice):
    llm = FakeLLM(["{}"])
    client = client_factory(llm=llm, question_min_chunk_chars=50)
    collection_id = make_collection(client, alice)
    response = generate(client, alice, collection_id)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "no_source_material"
    assert llm.calls == []


def test_chunks_shorter_than_the_minimum_are_not_used(setup, alice):
    client, llm, collection_id, _ = setup([reply(mcq())], question_min_chunk_chars=4000)
    assert generate(client, alice, collection_id).status_code == 409
    assert llm.calls == []


# ---- Filters ----


def test_document_filter_and_unknown_filters(setup, alice):
    client, _, collection_id, document_id = setup([reply(mcq())])
    other = make_collection(client, alice, "Other")
    foreign = upload_one(
        client, alice, 
        other, name="other.pdf", 
        pages=["Volcanoes erupt lava " * 5])

    assert generate(client, alice, collection_id, document_id=foreign).status_code == 404
    assert generate(client, alice, collection_id, topic_id=str(uuid.uuid4())).status_code == 404
    ok = generate(client, alice, collection_id, document_id=document_id)
    assert ok.status_code == 201
    assert list_questions(client, alice, collection_id, document_id=document_id)["total"] == 1
    assert list_questions(client, alice, collection_id, kind="short_answer")["total"] == 0


# ---- Reading, deleting, lifecycle ----


def test_get_list_and_delete(setup, alice):
    client, _, collection_id, _ = setup([reply(mcq())])
    question_id = generate(client, alice, collection_id).json()["questions"][0]["id"]

    assert client.get(f"{QUESTIONS}/{question_id}", headers=alice).json()["id"] == question_id
    assert client.delete(f"{QUESTIONS}/{question_id}", headers=alice).status_code == 204
    assert client.get(f"{QUESTIONS}/{question_id}", headers=alice).status_code == 404
    assert client.delete(f"{QUESTIONS}/{question_id}", headers=alice).status_code == 404
    assert list_questions(client, alice, collection_id)["total"] == 0


def test_questions_are_removed_with_their_document(setup, alice):
    client, _, collection_id, document_id = setup([reply(mcq())])
    generate(client, alice, collection_id)
    assert client.delete(f"{DOCUMENTS}/{document_id}", headers=alice).status_code == 204
    assert list_questions(client, alice, collection_id)["total"] == 0


def test_reprocessing_keeps_questions_but_clears_the_chunk_link(setup, alice):
    client, _, collection_id, document_id = setup([reply(mcq())])
    question_id = generate(client, alice, collection_id).json()["questions"][0]["id"]

    assert client.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=alice).status_code == 202

    answer = client.get(f"{QUESTIONS}/{question_id}/answer", headers=alice).json()
    assert answer["source"]["chunk_id"] is None
    assert answer["source"]["page_number"] == 1 and "Mitochondria" in answer["source"]["excerpt"]


def test_deleting_a_collection_removes_its_questions(setup, alice):
    client, _, collection_id, _ = setup([reply(mcq())])
    question_id = generate(client, alice, collection_id).json()["questions"][0]["id"]
    assert client.delete(f"{COLLECTIONS}/{collection_id}", headers=alice).status_code == 204
    assert client.get(f"{QUESTIONS}/{question_id}", headers=alice).status_code == 404


# ---- Access control and validation ----


def test_other_users_cannot_touch_a_users_questions(setup, alice, bob):
    client, llm, collection_id, _ = setup([reply(mcq())])
    question_id = generate(client, alice, collection_id).json()["questions"][0]["id"]
    calls_before = len(llm.calls)

    probes = [
        generate(client, bob, collection_id),
        client.get(f"{COLLECTIONS}/{collection_id}/questions", headers=bob),
        client.get(f"{QUESTIONS}/{question_id}", headers=bob),
        client.get(f"{QUESTIONS}/{question_id}/answer", headers=bob),
        client.delete(f"{QUESTIONS}/{question_id}", headers=bob),
    ]
    assert [response.status_code for response in probes] == [404] * len(probes)
    assert len(llm.calls) == calls_before
    assert list_questions(client, alice, collection_id)["total"] == 1


def test_questions_require_authentication(setup, alice):
    client, _, collection_id, _ = setup([reply(mcq())])
    question_id = generate(client, alice, collection_id).json()["questions"][0]["id"]
    url = f"{COLLECTIONS}/{collection_id}/questions/generate"
    assert client.post(url, json={}).status_code == 401
    assert client.get(f"{COLLECTIONS}/{collection_id}/questions").status_code == 401
    assert client.get(f"{QUESTIONS}/{question_id}/answer").status_code == 401


@pytest.mark.parametrize(
    "payload",
    [{"count": 0}, {"count": 11}, {"kind": "essay"}, {"x": 1}, {"topic_id": "nope"}],
)
def test_invalid_payloads_are_rejected_before_the_llm_is_called(setup, alice, payload):
    client, llm, collection_id, _ = setup([reply(mcq())])
    assert generate(client, alice, collection_id, **payload).status_code == 422
    assert llm.calls == []


def test_unknown_and_malformed_question_ids(client, alice):
    assert client.get(f"{QUESTIONS}/{uuid.uuid4()}", headers=alice).status_code == 404
    assert client.get(f"{QUESTIONS}/not-a-uuid", headers=alice).status_code == 422