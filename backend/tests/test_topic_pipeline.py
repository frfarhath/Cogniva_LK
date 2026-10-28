# backend/tests/test_topic_pipeline.py
"""Topics through the whole pipeline: upload, reprocess, failure handling and delete."""

import uuid

import pytest
from sqlalchemy import func, select

from app.ingestion.errors import IngestionError
from app.models import DocumentSection, Topic, TopicAlias
from tests.pdf_factory import make_pdf, make_structured_pdf

COLLECTIONS = "/api/v1/collections"
DOCUMENTS = "/api/v1/documents"
BODY = "The cell is the basic unit of life and every organism is made of cells. " * 6


def make_collection(client, headers, name="Biology") -> str:
    response = client.post(COLLECTIONS, json={"name": name}, headers=headers)
    assert response.status_code == 201
    return response.json()["id"]


def upload_pdf(client, headers, collection_id, data, name="notes.pdf") -> str:
    response = client.post(
        f"{COLLECTIONS}/{collection_id}/documents",
        files=[("files", (name, data, "application/pdf"))],
        headers=headers,
    )
    assert response.status_code == 202, response.text
    return response.json()["results"][0]["document_id"]


def status_of(client, headers, document_id) -> dict:
    return client.get(f"{DOCUMENTS}/{document_id}/status", headers=headers).json()


def topic_names(session_factory) -> list[str]:
    with session_factory() as db:
        return sorted(db.scalars(select(Topic.name)))


def section_titles(session_factory, document_id) -> list[str]:
    with session_factory() as db:
        return list(
            db.scalars(
                select(DocumentSection.title)
                .where(DocumentSection.document_id == uuid.UUID(document_id))
                .order_by(DocumentSection.ordinal)
            )
        )


def count(session_factory, model) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(model))


def cells_genetics():
    return make_structured_pdf([("Cells", BODY), (None, BODY), ("Genetics", BODY)])


def cells_evolution():
    return make_structured_pdf([("Cells", BODY), ("Evolution", BODY)])


def test_upload_detects_sections_and_creates_topics(client, alice, session_factory):
    document_id = upload_pdf(client, alice, make_collection(client, alice), cells_genetics())

    assert status_of(client, alice, document_id)["status"] == "ready"
    assert section_titles(session_factory, document_id) == ["Cells", "Genetics"]
    assert topic_names(session_factory) == ["Cells", "Genetics"]
    assert count(session_factory, TopicAlias) == 2


def test_the_same_heading_in_two_documents_shares_one_topic(client, alice, session_factory):
    collection_id = make_collection(client, alice)
    upload_pdf(client, alice, collection_id, cells_genetics(), "a.pdf")
    upload_pdf(client, alice, collection_id, cells_evolution(), "b.pdf")
    assert topic_names(session_factory) == ["Cells", "Evolution", "Genetics"]


def test_a_document_without_headings_is_ready_with_no_topics(client, alice, session_factory):
    document_id = upload_pdf(client, alice, make_collection(client, alice), make_pdf([BODY]))
    assert status_of(client, alice, document_id)["status"] == "ready"
    assert section_titles(session_factory, document_id) == []
    assert topic_names(session_factory) == []


def test_reprocess_replaces_sections_without_duplicates(client, alice, session_factory):
    document_id = upload_pdf(client, alice, make_collection(client, alice), cells_genetics())

    assert client.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=alice).status_code == 202

    status = status_of(client, alice, document_id)
    assert (status["status"], status["processing_attempts"]) == ("ready", 2)
    assert section_titles(session_factory, document_id) == ["Cells", "Genetics"]
    assert count(session_factory, DocumentSection) == 2
    assert topic_names(session_factory) == ["Cells", "Genetics"]


def test_deleting_a_document_removes_topics_nobody_else_uses(client, alice, session_factory):
    collection_id = make_collection(client, alice)
    first = upload_pdf(client, alice, collection_id, cells_genetics(), "a.pdf")
    second = upload_pdf(client, alice, collection_id, cells_evolution(), "b.pdf")

    assert client.delete(f"{DOCUMENTS}/{first}", headers=alice).status_code == 204
    assert topic_names(session_factory) == ["Cells", "Evolution"]

    assert client.delete(f"{DOCUMENTS}/{second}", headers=alice).status_code == 204
    assert topic_names(session_factory) == []
    assert count(session_factory, TopicAlias) == 0


@pytest.mark.parametrize(
    ("raised", "code"),
    [
        (
            IngestionError(
                "extracting_topics",
                "structure_timeout",
                "Too slow.",
            ),
            "structure_timeout",
        ),
        (RuntimeError("secret detail at /private/path"), "topic_extraction_failed"),
    ],
)
def test_section_detection_failure_keeps_the_text(
    client, alice, session_factory, monkeypatch, raised, code
):
    def boom(*_args, **_kwargs):
        raise raised

    monkeypatch.setattr("app.ingestion.pipeline.extract_structure", boom)
    document_id = upload_pdf(client, alice, make_collection(client, alice), cells_genetics())

    status = status_of(client, alice, document_id)
    assert status["status"] == "partially_failed"
    assert status["is_terminal"] is True
    assert status["error"]["code"] == code
    assert status["error"]["stage"] == "extracting_topics"
    assert status["chunk_count"] >= 1
    assert "secret detail" not in str(status)
    assert topic_names(session_factory) == []


def test_a_partially_failed_document_can_be_reprocessed(
    client, alice, session_factory, monkeypatch
):
    def boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.ingestion.pipeline.extract_structure", boom)
    document_id = upload_pdf(client, alice, make_collection(client, alice), cells_genetics())
    assert status_of(client, alice, document_id)["status"] == "partially_failed"

    monkeypatch.undo()
    assert client.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=alice).status_code == 202

    status = status_of(client, alice, document_id)
    assert status["status"] == "ready"
    assert status["error"] is None
    assert topic_names(session_factory) == ["Cells", "Genetics"]


def test_topic_refresh_failure_keeps_text_and_sections(client, alice, session_factory, monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("database hiccup")

    monkeypatch.setattr("app.ingestion.pipeline.refresh_collection", boom)
    document_id = upload_pdf(client, alice, make_collection(client, alice), cells_genetics())

    status = status_of(client, alice, document_id)
    assert status["status"] == "partially_failed"
    assert status["error"]["code"] == "topic_refresh_failed"
    assert status["chunk_count"] >= 1
    assert section_titles(session_factory, document_id) == ["Cells", "Genetics"]
    assert topic_names(session_factory) == []