# backend/tests/test_answer_api.py
"""Grounded answers end to end (hashing embedder + scripted LLM, no network)."""

import json

import pytest

from app.llm.base import LLMAuthError, LLMRateLimitError, LLMTimeoutError
from tests.fake_embedder import HashingEmbedder
from tests.fake_llm import FakeLLM
from tests.test_documents import make_collection, upload_one

COLLECTIONS = "/api/v1/collections"
MITO = "Mitochondria produce energy for the cell."


def reply(answer: str, insufficient: bool = False) -> str:
    return json.dumps({"answer": answer, "insufficient_evidence": insufficient})


@pytest.fixture
def setup(client_factory, alice):
    def build(replies, **overrides):
        llm = FakeLLM(replies)
        client = client_factory(
            embedder=HashingEmbedder(), 
            llm=llm, 
            evidence_min_score=0.5, 
            **overrides)
        collection_id = make_collection(client, alice)
        upload_one(client, alice, collection_id)
        return client, llm, collection_id

    return build


def ask(client, headers, collection_id, question=MITO, **extra):
    return client.post(
        f"{COLLECTIONS}/{collection_id}/answer",
        json={"question": question, **extra},
        headers=headers,
    )


def test_verified_answer_comes_with_numbered_sources(setup, alice):
    client, llm, collection_id = setup([reply("Mitochondria produce energy for the cell [S1].")])
    response = ask(client, alice, collection_id, top_k=2)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "answered" and body["message"] is None
    assert body["answer"] == "Mitochondria produce energy for the cell [S1]."
    assert body["model"] == "fake-llm"
    assert [(s["source_id"], s["page_number"]) for s in body["sources"]] == [("S1", 1)]
    assert body["sources"][0]["document_filename"] == "notes.pdf"
    assert body["evidence"]["sufficient"] is True
    assert body["verification"]["citations_valid"] and body["verification"]["faithful"]
    assert body["verification"]["cited_source_ids"] == ["S1"]

    system, user = llm.calls[0]
    assert "ONLY" in system.content
    assert '<source id="S1" file="notes.pdf" page="1">' in user.content
    assert f"Question: {MITO}" in user.content


def test_weak_evidence_never_calls_the_llm(setup, alice):
    client, llm, collection_id = setup([reply("should not be used [S1].")])
    body = ask(client, 
               alice, 
               collection_id, 
               question="Quantum chromodynamics gluon confinement").json()

    assert body["status"] == "insufficient_evidence"
    assert body["answer"] is None and body["sources"] == [] and body["verification"] is None
    assert body["evidence"]["sufficient"] is False
    assert llm.calls == []


def test_model_can_decline(setup, alice):
    client, llm, collection_id = setup([reply("", insufficient=True)])
    body = ask(client, alice, collection_id).json()
    assert body["status"] == "insufficient_evidence" and body["answer"] is None
    assert len(llm.calls) == 1


def test_invalid_citation_makes_the_answer_unverified(setup, alice):
    client, _, collection_id = setup([reply("Mitochondria produce energy for the cell [S9].")])
    body = ask(client, alice, collection_id).json()
    assert body["status"] == "unverified" and body["message"]
    assert body["answer"] is not None
    assert body["verification"]["invalid_citations"] == ["S9"]
    assert body["verification"]["citations_valid"] is False


def test_invented_claims_are_flagged(setup, alice):
    client, _, collection_id = setup([reply("Mitochondria were discovered on Mars in 1950 [S1].")])
    body = ask(client, alice, collection_id).json()
    assert body["status"] == "unverified"
    assert body["verification"]["faithful"] is False
    assert body["verification"]["unsupported_sentences"][0]["support"] < 0.6


def test_missing_citations_are_reported(setup, alice):
    client, _, collection_id = setup([reply("Mitochondria produce energy for the cell.")])
    body = ask(client, alice, collection_id).json()
    assert body["status"] == "unverified"
    assert body["verification"]
    assert body["verification"]["uncited_sentences"] == [
        "Mitochondria produce energy for the cell."
    ]


def test_unusable_model_output_is_a_503_after_one_repair(setup, alice):
    client, llm, collection_id = setup(["not json"])
    response = ask(client, alice, collection_id)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"
    assert len(llm.calls) == 2


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (LLMTimeoutError(), 504, "llm_timeout"),
        (LLMRateLimitError(), 429, "llm_rate_limited"),
        (LLMAuthError(), 503, "llm_unavailable"),
    ],
)
def test_provider_errors_map_to_safe_api_errors(setup, alice, error, status, code):
    client, _, collection_id = setup([error])
    response = ask(client, alice, collection_id)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_answering_reports_missing_configuration(client_factory, alice):
    no_llm = client_factory(embedder=HashingEmbedder())
    collection_id = make_collection(no_llm, alice)
    response = ask(no_llm, alice, collection_id)
    assert (
        response.status_code, 
        response.json()["error"]["code"]) == (503, "llm_not_configured")

    no_search = client_factory(llm=FakeLLM(["{}"]))
    collection_id = make_collection(
        no_search,
        alice,
        name="Biology without search",
    )
    response = ask(no_search, alice, collection_id)
    assert (response.status_code, 
            response.json()["error"]["code"]) == (503, "retrieval_not_configured")


def test_access_control_and_validation(setup, alice, bob):
    client, llm, collection_id = setup([reply("x [S1].")])
    assert client.post(f"{COLLECTIONS}/{collection_id}/answer", 
                       json={"question": "q"}).status_code == 401
    assert ask(client, bob, collection_id).status_code == 404
    for payload in ({}, {"question": ""}, {"question": "ok", "top_k": 11}, 
                    {"question": "ok", "x": 1}):
        response = client.post(f"{COLLECTIONS}/{collection_id}/answer", 
                               json=payload, headers=alice)
        assert response.status_code == 422
    assert llm.calls == []