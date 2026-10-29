# backend/tests/test_attempt_api.py
"""Quiz attempts and progress end to end (scripted LLM; one single-chunk document)."""

import pytest

from tests.fake_llm import FakeLLM
from tests.test_documents import make_collection, upload_one
from tests.test_question_api import COLLECTIONS, PAGES, QUESTIONS, generate, mcq, reply, short


@pytest.fixture
def setup(client_factory, alice):
    def build(replies):
        client = client_factory(llm=FakeLLM(replies), question_min_chunk_chars=50)
        collection_id = make_collection(client, alice)
        upload_one(client, alice, collection_id, pages=PAGES)
        return client, collection_id

    return build


def new_question(client, headers, collection_id, **payload) -> str:
    response = generate(client, headers, collection_id, **payload)
    assert response.status_code == 201, response.text
    return response.json()["questions"][0]["id"]


def attempt(client, headers, question_id, **payload):
    return client.post(f"{QUESTIONS}/{question_id}/attempts", json=payload, headers=headers)


def attempts_url(collection_id) -> str:
    return f"{COLLECTIONS}/{collection_id}/attempts"


def progress(client, headers, collection_id) -> dict:
    response = client.get(f"{COLLECTIONS}/{collection_id}/progress", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


# ---- Grading ----


def test_mcq_attempt_is_graded_and_reveals_the_answer(setup, alice):
    client, collection_id = setup([reply(mcq())])
    question_id = new_question(client, alice, collection_id)

    right = attempt(client, alice, question_id, selected_index=0)
    assert right.status_code == 201, right.text
    body = right.json()
    assert (body["is_correct"], body["score"], body["kind"]) == (True, 1.0, "mcq")
    assert (body["correct_index"], body["correct_answer"]) == (0, "Mitochondria")
    assert body["selected_index"] == 0 and body["response_text"] is None
    assert body["explanation"] and body["source"]["page_number"] == 1

    wrong = attempt(client, alice, question_id, selected_index=2).json()
    assert (wrong["is_correct"], wrong["score"]) == (False, 0.0)
    assert wrong["correct_index"] == 0


def test_short_answer_attempt_is_graded_by_word_overlap(setup, alice):
    client, collection_id = setup([reply(short())])
    question_id = new_question(client, alice, collection_id, kind="short_answer", count=1)

    good = attempt(client, alice, question_id, response_text="  the cellular respiration  ")
    assert good.json()["is_correct"] is True
    assert good.json()["response_text"] == "the cellular respiration"
    assert good.json()["correct_answer"] == "Cellular respiration"

    partial = attempt(client, alice, question_id, response_text="respiration").json()
    assert (partial["is_correct"], partial["score"]) == (False, 0.5)
    assert attempt(client, alice, question_id, response_text="volcano").json()["score"] == 0.0


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"response_text": "text for an mcq"},
        {"selected_index": 0, "response_text": "both"},
        {"selected_index": 4},
        {"selected_index": -1},
        {"selected_index": 0, "extra": 1},
    ],
)
def test_invalid_mcq_attempts_are_rejected(setup, alice, payload):
    client, collection_id = setup([reply(mcq())])
    question_id = new_question(client, alice, collection_id)
    assert attempt(client, alice, question_id, **payload).status_code == 422
    assert client.get(attempts_url(collection_id), headers=alice).json()["total"] == 0


def test_invalid_short_answer_attempts_are_rejected(setup, alice):
    client, collection_id = setup([reply(short())])
    question_id = new_question(client, alice, collection_id, kind="short_answer", count=1)
    for payload in ({}, {"response_text": "   "}, {"selected_index": 1}):
        response = attempt(client, alice, question_id, **payload)
        assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_attempt"


# ---- History and progress ----


def test_attempts_are_listed_and_summarised(setup, alice):
    client, collection_id = setup([reply(mcq())])
    question_id = new_question(client, alice, collection_id)
    assert progress(client, alice, collection_id) == {
        "attempts": 0,
        "correct": 0,
        "accuracy": 0.0,
        "questions_attempted": 0,
        "questions_total": 1,
        "topics": [],
    }

    attempt(client, alice, question_id, selected_index=0)
    attempt(client, alice, question_id, selected_index=3)

    listing = client.get(attempts_url(collection_id), headers=alice).json()
    assert listing["total"] == 2
    assert sorted(item["selected_index"] for item in listing["items"]) == [0, 3]
    only = client.get(
        attempts_url(collection_id), params={"question_id": question_id}, headers=alice
    ).json()
    assert only["total"] == 2

    assert progress(client, alice, collection_id) == {
        "attempts": 2,
        "correct": 1,
        "accuracy": 0.5,
        "questions_attempted": 1,
        "questions_total": 1,
        "topics": [
            {"topic_id": None, "topic_name": None, "attempts": 2, "correct": 1, "accuracy": 0.5}
        ],
    }


def test_reset_clears_attempts_but_keeps_questions(setup, alice):
    client, collection_id = setup([reply(mcq())])
    question_id = new_question(client, alice, collection_id)
    attempt(client, alice, question_id, selected_index=0)

    assert client.delete(attempts_url(collection_id), headers=alice).status_code == 204

    assert progress(client, alice, collection_id)["attempts"] == 0
    assert client.get(f"{QUESTIONS}/{question_id}", headers=alice).status_code == 200


def test_attempts_are_removed_with_their_question(setup, alice):
    client, collection_id = setup([reply(mcq())])
    question_id = new_question(client, alice, collection_id)
    attempt(client, alice, question_id, selected_index=0)

    assert client.delete(f"{QUESTIONS}/{question_id}", headers=alice).status_code == 204

    assert client.get(attempts_url(collection_id), headers=alice).json()["total"] == 0


# ---- Access control ----


def test_other_users_cannot_touch_a_users_attempts(setup, alice, bob):
    client, collection_id = setup([reply(mcq())])
    question_id = new_question(client, alice, collection_id)
    attempt(client, alice, question_id, selected_index=0)

    probes = [
        attempt(client, bob, question_id, selected_index=0),
        client.get(attempts_url(collection_id), headers=bob),
        client.get(f"{COLLECTIONS}/{collection_id}/progress", headers=bob),
        client.delete(attempts_url(collection_id), headers=bob),
    ]
    assert [response.status_code for response in probes] == [404] * len(probes)
    assert progress(client, alice, collection_id)["attempts"] == 1


def test_attempts_require_authentication(setup, alice):
    client, collection_id = setup([reply(mcq())])
    question_id = new_question(client, alice, collection_id)
    assert client.post(f"{QUESTIONS}/{question_id}/attempts", json={}).status_code == 401
    assert client.get(attempts_url(collection_id)).status_code == 401
    assert client.get(f"{COLLECTIONS}/{collection_id}/progress").status_code == 401
