# backend/tests/test_retrieval.py
"""Embeddings, the per-collection FAISS index and search, end to end.

Uses the deterministic HashingEmbedder, so no model is downloaded. A query that repeats a
chunk's text word for word scores about 1.0 against that chunk.
"""

import uuid

import pytest
from sqlalchemy import func, select

from app.embeddings.base import EmbeddingError
from app.models import ChunkEmbedding
from tests.fake_embedder import HashingEmbedder
from tests.test_documents import make_collection, upload_one
from tests.test_topic_api import topic_ids, two_documents
from tests.test_topic_pipeline import status_of

COLLECTIONS = "/api/v1/collections"
DOCUMENTS = "/api/v1/documents"
MITO = "Mitochondria produce energy for the cell."
LAVA = "Volcanoes erupt molten lava."


class FlakyEmbedder(HashingEmbedder):
    def __init__(self) -> None:
        super().__init__()
        self.fail = True

    def embed_passages(self, texts):
        if self.fail:
            raise EmbeddingError("boom")
        return super().embed_passages(texts)


@pytest.fixture
def rclient(client_factory):
    return client_factory(embedder=HashingEmbedder())


def search(client, headers, collection_id, **payload):
    response = client.post(f"{COLLECTIONS}/{collection_id}/search", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def index_status(client, headers, collection_id) -> dict:
    response = client.get(f"{COLLECTIONS}/{collection_id}/index", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


# ---- Configuration and access ----


def test_search_needs_authentication(rclient, alice):
    collection_id = make_collection(rclient, alice)
    response = rclient.post(f"{COLLECTIONS}/{collection_id}/search", json={"query": "x"})
    assert response.status_code == 401


def test_search_reports_when_retrieval_is_not_configured(client, alice):
    collection_id = make_collection(client, alice)
    response = client.post(
        f"{COLLECTIONS}/{collection_id}/search", json={"query": "cells"}, headers=alice
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "retrieval_not_configured"
    assert index_status(client, alice, collection_id)["configured"] is False


def test_documents_still_become_ready_without_an_embedder(client, alice, session_factory):
    document_id = upload_one(client, alice, make_collection(client, alice))
    assert status_of(client, alice, document_id)["status"] == "ready"
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(ChunkEmbedding)) == 0


def test_other_users_cannot_search_reindex_or_inspect_a_collection(rclient, alice, bob):
    collection_id = make_collection(rclient, alice)
    upload_one(rclient, alice, collection_id)

    probes = [
        rclient.post(f"{COLLECTIONS}/{collection_id}/search", json={"query": MITO}, headers=bob),
        rclient.post(f"{COLLECTIONS}/{collection_id}/reindex", headers=bob),
        rclient.get(f"{COLLECTIONS}/{collection_id}/index", headers=bob),
    ]
    assert [response.status_code for response in probes] == [404] * len(probes)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"query": ""},
        {"query": "   "},
        {"query": "x" * 1001},
        {"query": "ok", "top_k": 0},
        {"query": "ok", "top_k": 21},
        {"query": "ok", "min_score": 2},
        {"query": "ok", "owner_id": "x"},
    ],
)
def test_invalid_search_payloads_are_rejected(rclient, alice, payload):
    collection_id = make_collection(rclient, alice)
    response = rclient.post(
        f"{COLLECTIONS}/{collection_id}/search", json=payload, headers=alice
    )
    assert response.status_code == 422


# ---- Embedding and search ----


def test_upload_embeds_every_chunk_and_builds_the_index(rclient, alice, session_factory):
    collection_id = make_collection(rclient, alice)
    document_id = upload_one(rclient, alice, collection_id)

    status = status_of(rclient, alice, document_id)
    assert status["status"] == "ready"
    with session_factory() as db:
        embeddings = db.scalar(select(func.count()).select_from(ChunkEmbedding))
    assert embeddings == status["chunk_count"] == 2

    index = index_status(rclient, alice, collection_id)
    assert index["configured"] is True
    assert index["model_name"] == "hashing-test"
    assert (index["total_chunks"], index["embedded_chunks"], index["indexed_chunks"]) == (2, 2, 2)
    assert index["up_to_date"] is True
    assert index["built_at"] is not None


def test_search_returns_cited_passages_best_first(rclient, alice):
    collection_id = make_collection(rclient, alice)
    document_id = upload_one(rclient, alice, collection_id, name="cells.pdf")

    body = search(rclient, alice, collection_id, query=MITO, top_k=2)

    assert body["query"] == MITO
    top, second = body["results"]
    assert top["document_id"] == document_id
    assert top["document_filename"] == "cells.pdf"
    assert top["page_number"] == 1
    assert "Mitochondria" in top["content"]
    assert top["score"] == pytest.approx(1.0, abs=1e-3)
    assert second["page_number"] == 2
    assert top["score"] > second["score"]


def test_min_score_drops_weak_hits(rclient, alice):
    collection_id = make_collection(rclient, alice)
    upload_one(rclient, alice, collection_id)
    body = search(rclient, alice, collection_id, query=LAVA, min_score=0.99)
    assert body["results"] == []


def test_search_of_an_empty_collection_returns_nothing(rclient, alice):
    collection_id = make_collection(rclient, alice)
    assert search(rclient, alice, collection_id, query=MITO)["results"] == []


def test_search_never_crosses_collections(rclient, alice):
    first = make_collection(rclient, alice, "Biology")
    second = make_collection(rclient, alice, "Geography")
    upload_one(rclient, alice, first, name="bio.pdf")
    upload_one(rclient, alice, second, name="geo.pdf", pages=[LAVA])

    in_second = search(rclient, alice, second, query=MITO, top_k=10)["results"]
    assert {r["document_filename"] for r in in_second} == {"geo.pdf"}
    in_first = search(rclient, alice, first, query=LAVA, top_k=10)["results"]
    assert {r["document_filename"] for r in in_first} == {"bio.pdf"}


def test_reprocessing_does_not_duplicate_index_entries(rclient, alice):
    collection_id = make_collection(rclient, alice)
    document_id = upload_one(rclient, alice, collection_id)

    assert rclient.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=alice).status_code == 202

    index = index_status(rclient, alice, collection_id)
    assert (index["total_chunks"], index["indexed_chunks"]) == (2, 2)
    assert len(search(rclient, alice, collection_id, query=MITO, top_k=20)["results"]) == 2


# ---- Topic filter ----


def test_topic_filter_limits_results_to_the_topics_pages(rclient, alice):
    collection_id, _, _ = two_documents(rclient, alice)
    ids = topic_ids(rclient, alice, collection_id)
    query = "the cell is the basic unit of life"

    everything = search(rclient, alice, collection_id, query=query, top_k=20)
    assert len(everything["results"]) == 5

    def places(topic: str) -> set[tuple[str, int]]:
        body = search(rclient, alice, collection_id, query=query, top_k=20, topic_id=ids[topic])
        assert body["topic_id"] == ids[topic]
        return {(r["document_filename"], r["page_number"]) for r in body["results"]}

    assert places("Genetics") == {("a.pdf", 3)}
    assert places("Evolution") == {("b.pdf", 2)}
    assert places("Cells") == {("a.pdf", 1), ("a.pdf", 2), ("a.pdf", 3), ("b.pdf", 1), ("b.pdf", 2)}


def test_topic_from_another_collection_or_user_is_not_found(rclient, alice, bob):
    collection_id, _, _ = two_documents(rclient, alice)
    other = make_collection(rclient, alice, "Chemistry")
    cells = topic_ids(rclient, alice, collection_id)["Cells"]

    wrong_collection = rclient.post(
        f"{COLLECTIONS}/{other}/search", json={"query": "cell", "topic_id": cells}, headers=alice
    )
    assert wrong_collection.status_code == 404

    bobs = make_collection(rclient, bob)
    wrong_user = rclient.post(
        f"{COLLECTIONS}/{bobs}/search", json={"query": "cell", "topic_id": cells}, headers=bob
    )
    assert wrong_user.status_code == 404

    unknown = rclient.post(
        f"{COLLECTIONS}/{collection_id}/search",
        json={"query": "cell", "topic_id": str(uuid.uuid4())},
        headers=alice,
    )
    assert unknown.status_code == 404


# ---- Lifecycle ----


def test_deleting_a_document_updates_the_index(rclient, alice):
    collection_id = make_collection(rclient, alice)
    first = upload_one(rclient, alice, collection_id, name="one.pdf", pages=[MITO])
    upload_one(rclient, alice, collection_id, name="two.pdf", pages=[LAVA])
    assert index_status(rclient, alice, collection_id)["indexed_chunks"] == 2

    assert rclient.delete(f"{DOCUMENTS}/{first}", headers=alice).status_code == 204

    assert index_status(rclient, alice, collection_id)["indexed_chunks"] == 1
    results = search(rclient, alice, collection_id, query=MITO, top_k=10)["results"]
    assert [r["document_filename"] for r in results] == ["two.pdf"]


def test_deleting_the_last_document_removes_the_index(rclient, alice):
    collection_id = make_collection(rclient, alice)
    document_id = upload_one(rclient, alice, collection_id)

    assert rclient.delete(f"{DOCUMENTS}/{document_id}", headers=alice).status_code == 204

    assert rclient.app.state.index_store.info(uuid.UUID(collection_id)) is None
    assert index_status(rclient, alice, collection_id)["indexed_chunks"] == 0
    assert search(rclient, alice, collection_id, query=MITO)["results"] == []


def test_deleting_a_collection_removes_its_index_files(rclient, alice):
    collection_id = make_collection(rclient, alice)
    upload_one(rclient, alice, collection_id)
    index_dir = rclient.app.state.settings.faiss_dir / collection_id
    assert index_dir.exists()

    assert rclient.delete(f"{COLLECTIONS}/{collection_id}", headers=alice).status_code == 204
    assert not index_dir.exists()


def test_changing_the_model_requires_a_reindex(rclient, alice):
    collection_id = make_collection(rclient, alice)
    upload_one(rclient, alice, collection_id)

    rclient.app.state.embedder = HashingEmbedder(dimension=32, model_name="model-b")

    mismatch = rclient.post(
        f"{COLLECTIONS}/{collection_id}/search", json={"query": MITO}, headers=alice
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "index_model_mismatch"
    assert index_status(rclient, alice, collection_id)["up_to_date"] is False

    response = rclient.post(f"{COLLECTIONS}/{collection_id}/reindex", headers=alice)
    assert response.status_code == 200
    assert response.json() == {"model_name": "model-b", "embedded_chunks": 2, "indexed_chunks": 2}

    assert index_status(rclient, alice, collection_id)["up_to_date"] is True
    assert search(rclient, alice, collection_id, query=MITO)["results"][0]["page_number"] == 1


def test_reindex_without_changes_embeds_nothing(rclient, alice):
    collection_id = make_collection(rclient, alice)
    upload_one(rclient, alice, collection_id)
    body = rclient.post(f"{COLLECTIONS}/{collection_id}/reindex", headers=alice).json()
    assert (body["embedded_chunks"], body["indexed_chunks"]) == (0, 2)


# ---- Failure handling ----


def test_embedding_failure_keeps_the_text_and_can_be_reprocessed(client_factory, alice):
    embedder = FlakyEmbedder()
    client = client_factory(embedder=embedder)
    collection_id = make_collection(client, alice)
    document_id = upload_one(client, alice, collection_id)

    status = status_of(client, alice, document_id)
    assert status["status"] == "partially_failed"
    assert status["is_terminal"] is True
    assert status["error"]["stage"] == "embedding"
    assert status["error"]["code"] == "embedding_failed"
    assert "boom" not in str(status)
    assert status["chunk_count"] == 2
    assert index_status(client, alice, collection_id)["indexed_chunks"] == 0

    embedder.fail = False
    assert client.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=alice).status_code == 202

    status = status_of(client, alice, document_id)
    assert (status["status"], status["error"]) == ("ready", None)
    assert index_status(client, alice, collection_id)["indexed_chunks"] == 2