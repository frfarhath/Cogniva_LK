# backend/tests/test_evaluation_api.py
import uuid

import pytest

from tests.fake_embedder import HashingEmbedder
from tests.test_documents import make_collection, upload_one

COLLECTIONS = "/api/v1/collections"
MITO = "Mitochondria produce energy for the cell."


@pytest.fixture
def rclient(client_factory):
    return client_factory(embedder=HashingEmbedder())


def evaluate(client, headers, collection_id, payload):
    return client.post(
        f"{COLLECTIONS}/{collection_id}/evaluation/retrieval", json=payload, headers=headers
    )


def test_labelled_queries_are_scored(rclient, alice):
    collection_id = make_collection(rclient, alice)
    document_id = upload_one(rclient, alice, collection_id)
    page = lambda number: [{"document_id": document_id, "page_number": number}]  # noqa: E731

    response = evaluate(
        rclient, alice, collection_id,
        {"cases": [{"query": MITO, "relevant": page(1)}, 
                   {"query": MITO, "relevant": page(2)}], "ks": [2, 1]},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ks"] == [1, 2]
    first, second = body["cases"]
    assert [p["page_number"] for p in first["retrieved"]] == [1, 2]
    assert (first["metrics"]["hit@1"], first["metrics"]["mrr"]) == (1.0, 1.0)
    assert (second["metrics"]["hit@1"], 
            second["metrics"]["hit@2"], 
            second["metrics"]["mrr"]) == (0.0, 1.0, 0.5)
    assert body["aggregate"]["hit@1"] == 0.5


def test_unknown_pages_score_zero(rclient, alice):
    collection_id = make_collection(rclient, alice)
    upload_one(rclient, alice, collection_id)
    body = evaluate(
        rclient, alice, collection_id,
        {"cases": [{"query": MITO, "relevant": 
                    [{"document_id": str(uuid.uuid4()), "page_number": 1}]}]},
    ).json()
    assert body["aggregate"]["mrr"] == 0.0 and body["ks"] == [1, 3, 5]


def test_evaluation_is_owner_scoped_and_validated(rclient, alice, bob):
    collection_id = make_collection(rclient, alice)
    case = {"query": "q", "relevant": [{"document_id": str(uuid.uuid4()), "page_number": 1}]}
    assert evaluate(rclient, bob, collection_id, {"cases": [case]}).status_code == 404
    assert rclient.post(f"{COLLECTIONS}/{collection_id}/evaluation/retrieval", 
                        json={"cases": [case]}).status_code == 401
    for payload in ({}, {"cases": []}, {"cases": [case], "ks": [0]}, {"cases": [case], "ks": [21]},
                    {"cases": [{**case, "relevant": []}]}):
        assert evaluate(rclient, alice, collection_id, payload).status_code == 422