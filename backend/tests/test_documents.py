# backend/tests/test_documents.py
"""Upload, processing status, inspection, reprocessing, deletion and isolation."""

import uuid

import pytest
from sqlalchemy import func, select

from app.models import Chunk, Document, DocumentPage
from app.services.documents import sanitize_filename
from tests.pdf_factory import make_pdf

COLLECTIONS = "/api/v1/collections"
DOCUMENTS = "/api/v1/documents"

BIOLOGY = [
    "Mitochondria produce energy for the cell.",
    "Photosynthesis uses sunlight to make sugar.",
]


def make_collection(client, headers, name="Biology") -> str:
    response = client.post(COLLECTIONS, json={"name": name}, headers=headers)
    assert response.status_code == 201
    return response.json()["id"]


def pdf_file(name: str, pages: list[str]) -> tuple[str, bytes, str]:
    return (name, make_pdf(pages), "application/pdf")


def upload(client, headers, collection_id, files):
    payload = [("files", file) for file in files]
    return client.post(f"{COLLECTIONS}/{collection_id}/documents", files=payload, headers=headers)


def upload_one(client, headers, collection_id, name="notes.pdf", pages=None) -> str:
    response = upload(client, headers, collection_id, [pdf_file(name, pages or BIOLOGY)])
    assert response.status_code == 202, response.text
    return response.json()["results"][0]["document_id"]


def storage_pdfs(client):
    return sorted(client.app.state.settings.storage_dir.rglob("*.pdf"))


def leftover_tmp_files(client):
    tmp_dir = client.app.state.settings.storage_dir / ".tmp"
    return list(tmp_dir.iterdir()) if tmp_dir.exists() else []


def count_rows(session_factory, model, document_id) -> int:
    with session_factory() as db:
        return db.scalar(
            select(func.count()).select_from(model).where(model.document_id == document_id)
        )


# ---- sanitize_filename ----


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("notes.pdf", "notes.pdf"),
        ("../../etc/passwd.pdf", "passwd.pdf"),
        ("C:\\Users\\me\\Biology.PDF", "Biology.PDF"),
        ("  spaced name.pdf  ", "spaced name.pdf"),
        ("a\x00b\nc.pdf", "abc.pdf"),
        (None, ""),
        ("x" * 300 + ".pdf", "x" * 251 + ".pdf"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


# ---- Upload and processing ----


def test_multi_pdf_upload_is_processed_and_listed(client, alice):
    collection_id = make_collection(client, alice)
    response = upload(
        client,
        alice,
        collection_id,
        [pdf_file("cells.pdf", BIOLOGY), pdf_file("plants.pdf", ["Chlorophyll absorbs light."])],
    )

    assert response.status_code == 202
    body = response.json()
    assert (body["accepted"], body["duplicates"], body["rejected"]) == (2, 0, 0)
    assert [r["filename"] for r in body["results"]] == ["cells.pdf", "plants.pdf"]

    for result in body["results"]:
        status = client.get(f"{DOCUMENTS}/{result['document_id']}/status", headers=alice).json()
        assert status["status"] == "ready"
        assert status["is_terminal"] is True
        assert status["error"] is None
        assert status["chunk_count"] >= 1

    listing = client.get(f"{COLLECTIONS}/{collection_id}/documents", headers=alice).json()
    assert listing["total"] == 2
    collection = client.get(f"{COLLECTIONS}/{collection_id}", headers=alice).json()
    assert collection["document_count"] == 2


def test_document_detail_fields(client, alice):
    document_id = upload_one(client, alice, make_collection(client, alice), name="cells.pdf")
    detail = client.get(f"{DOCUMENTS}/{document_id}", headers=alice).json()

    assert detail["original_filename"] == "cells.pdf"
    assert detail["status"] == "ready"
    assert detail["page_count"] == 2
    assert len(detail["sha256"]) == 64
    assert detail["processing_attempts"] == 1
    assert detail["processed_at"] is not None


def test_chunks_preserve_page_provenance_and_can_be_filtered(client, alice):
    document_id = upload_one(client, alice, make_collection(client, alice))

    chunks = client.get(f"{DOCUMENTS}/{document_id}/chunks", headers=alice).json()
    pages = {
        word: chunk["page_number"]
        for chunk in chunks["items"]
        for word in ("Mitochondria", "Photosynthesis")
        if word in chunk["content"]
    }
    assert pages == {"Mitochondria": 1, "Photosynthesis": 2}

    second_page = client.get(
        f"{DOCUMENTS}/{document_id}/chunks", params={"page_number": 2}, headers=alice
    ).json()
    assert second_page["total"] >= 1
    assert {chunk["page_number"] for chunk in second_page["items"]} == {2}

    invalid = client.get(
        f"{DOCUMENTS}/{document_id}/chunks", params={"page_number": 0}, headers=alice
    )
    assert invalid.status_code == 422


def test_upload_requires_authentication(client, alice):
    collection_id = make_collection(client, alice)
    response = client.post(
        f"{COLLECTIONS}/{collection_id}/documents", files=[("files", pdf_file("a.pdf", BIOLOGY))]
    )
    assert response.status_code == 401


def test_original_filename_is_sanitized_and_stored_under_a_generated_name(client, alice):
    collection_id = make_collection(client, alice)
    response = upload(
        client, alice, collection_id, [pdf_file("../../etc/Biology Notes.pdf", BIOLOGY)]
    )
    document_id = response.json()["results"][0]["document_id"]

    detail = client.get(f"{DOCUMENTS}/{document_id}", headers=alice).json()
    assert detail["original_filename"] == "Biology Notes.pdf"
    stored = storage_pdfs(client)
    assert len(stored) == 1
    assert stored[0].parent.name == collection_id
    assert len(stored[0].stem) == 32  # random hex, not user text


# ---- Duplicates ----


def test_duplicate_upload_returns_the_existing_document(client, alice):
    collection_id = make_collection(client, alice)
    data = make_pdf(BIOLOGY)  # generate once: PyMuPDF output differs on every call
    first = upload(client, alice, collection_id, [("original.pdf", data, "application/pdf")])
    first_id = first.json()["results"][0]["document_id"]

    again = upload(client, alice, collection_id, [("copy.pdf", data, "application/pdf")])
    assert again.status_code == 200
    body = again.json()
    assert (body["accepted"], body["duplicates"]) == (0, 1)
    assert body["results"][0]["outcome"] == "duplicate"
    assert body["results"][0]["document_id"] == first_id

    listing = client.get(f"{COLLECTIONS}/{collection_id}/documents", headers=alice).json()
    assert listing["total"] == 1
    assert len(storage_pdfs(client)) == 1
    assert leftover_tmp_files(client) == []


def test_identical_files_in_one_request_store_only_one(client, alice):
    collection_id = make_collection(client, alice)
    same = make_pdf(BIOLOGY)
    response = upload(
        client,
        alice,
        collection_id,
        [("a.pdf", same, "application/pdf"), ("b.pdf", same, "application/pdf")],
    )
    body = response.json()
    assert response.status_code == 202
    assert (body["accepted"], body["duplicates"]) == (1, 1)
    assert body["results"][1]["document_id"] == body["results"][0]["document_id"]
    assert len(storage_pdfs(client)) == 1


def test_same_file_is_allowed_in_another_users_collection(client, alice, bob):
    files = [("same.pdf", make_pdf(BIOLOGY), "application/pdf")]  # identical bytes for both users
    first = upload(client, alice, make_collection(client, alice), files)
    assert first.json()["accepted"] == 1

    second = upload(client, bob, make_collection(client, bob), files)
    assert second.status_code == 202
    assert second.json()["accepted"] == 1


# ---- Validation and partial success ----


def test_bad_files_are_rejected_without_blocking_good_ones(client, alice):
    collection_id = make_collection(client, alice)
    response = upload(
        client,
        alice,
        collection_id,
        [
            pdf_file("good.pdf", BIOLOGY),
            ("notes.txt", b"plain text", "text/plain"),
            ("fake.pdf", b"hello, I am not a pdf", "application/pdf"),
            ("empty.pdf", b"", "application/pdf"),
            ("wrongtype.pdf", make_pdf(BIOLOGY), "text/plain"),
        ],
    )

    assert response.status_code == 202
    body = response.json()
    assert (body["accepted"], body["rejected"]) == (1, 4)
    outcomes = [(r["outcome"], r["error_code"]) for r in body["results"]]
    assert outcomes == [
        ("accepted", None),
        ("rejected", "unsupported_file_type"),
        ("rejected", "not_a_pdf"),
        ("rejected", "empty_file"),
        ("rejected", "unsupported_content_type"),
    ]
    assert len(storage_pdfs(client)) == 1
    assert leftover_tmp_files(client) == []


def test_upload_with_no_accepted_files_returns_200(client, alice):
    collection_id = make_collection(client, alice)
    response = upload(client, alice, collection_id, [("notes.txt", b"hi", "text/plain")])
    assert response.status_code == 200
    assert response.json()["accepted"] == 0


def test_oversized_file_is_rejected_and_cleaned_up(client_factory, alice):
    client = client_factory(max_upload_size_mb=1, max_files_per_upload=3)
    collection_id = make_collection(client, alice)
    too_big = b"%PDF-1.4\n" + b"0" * (1024 * 1024 + 10)

    response = upload(client, alice, collection_id, [("big.pdf", too_big, "application/pdf")])

    assert response.status_code == 200
    assert response.json()["results"][0]["error_code"] == "file_too_large"
    assert storage_pdfs(client) == []
    assert leftover_tmp_files(client) == []


def test_too_many_files_in_one_request_is_refused(client_factory, alice):
    client = client_factory(max_files_per_upload=2)
    collection_id = make_collection(client, alice)
    files = [pdf_file(f"d{i}.pdf", [f"Distinct content number {i}."]) for i in range(3)]

    response = upload(client, alice, collection_id, files)

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "too_many_files"
    listing = client.get(f"{COLLECTIONS}/{collection_id}/documents", headers=alice).json()
    assert listing["total"] == 0


def test_oversized_request_is_refused_before_parsing(client_factory, alice):
    client = client_factory(max_upload_size_mb=1, max_files_per_upload=1)  # body limit: 2 MiB
    collection_id = make_collection(client, alice)
    huge = b"%PDF-1.4\n" + b"0" * (3 * 1024 * 1024)

    response = upload(client, alice, collection_id, [("huge.pdf", huge, "application/pdf")])

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"
    assert storage_pdfs(client) == []


def test_upload_without_content_length_is_refused(client, alice):
    collection_id = make_collection(client, alice)
    response = client.post(
        f"{COLLECTIONS}/{collection_id}/documents",
        content=iter([b"--x--"]),
        headers={**alice, "Content-Type": "multipart/form-data; boundary=x"},
    )
    assert response.status_code == 411
    assert response.json()["error"]["code"] == "length_required"


def test_upload_to_unknown_collection_is_404(client, alice):
    response = upload(client, alice, uuid.uuid4(), [pdf_file("a.pdf", BIOLOGY)])
    assert response.status_code == 404
    assert storage_pdfs(client) == []


# ---- Processing outcomes ----


def test_pdf_without_text_is_accepted_then_reported_as_failed(client, alice):
    collection_id = make_collection(client, alice)
    response = upload(client, alice, collection_id, [pdf_file("scan.pdf", ["", ""])])
    document_id = response.json()["results"][0]["document_id"]

    status = client.get(f"{DOCUMENTS}/{document_id}/status", headers=alice).json()
    assert status["status"] == "failed"
    assert status["error"]["code"] == "no_extractable_text"
    assert status["error"]["stage"] == "extracting"

    failed = client.get(
        f"{COLLECTIONS}/{collection_id}/documents", params={"status": "failed"}, headers=alice
    ).json()
    assert failed["total"] == 1


def test_document_stays_pending_until_a_worker_runs_it(client_factory, alice):
    client = client_factory(inline=False)
    runner = client.app.state.job_runner
    collection_id = make_collection(client, alice)
    document_id = upload_one(client, alice, collection_id)

    status = client.get(f"{DOCUMENTS}/{document_id}/status", headers=alice).json()
    assert status["status"] == "pending"
    assert status["is_terminal"] is False
    assert len(runner.queued) == 1

    busy = client.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=alice)
    assert busy.status_code == 409
    assert busy.json()["error"]["code"] == "document_busy"

    runner.run_all()
    after = client.get(f"{DOCUMENTS}/{document_id}/status", headers=alice).json()
    assert after["status"] == "ready"


def test_list_filters_and_paginates(client, alice):
    collection_id = make_collection(client, alice)
    for index in range(3):
        upload_one(client, alice, collection_id, name=f"d{index}.pdf", pages=[f"Topic {index}."])

    url = f"{COLLECTIONS}/{collection_id}/documents"
    page = client.get(url, params={"limit": 2}, headers=alice).json()
    assert (page["total"], len(page["items"])) == (3, 2)
    assert client.get(url, params={"status": "ready"}, headers=alice).json()["total"] == 3
    assert client.get(url, params={"status": "failed"}, headers=alice).json()["total"] == 0
    assert client.get(url, params={"status": "bogus"}, headers=alice).status_code == 422


# ---- Reprocess ----


def test_reprocess_replaces_data_without_duplicating_it(client, alice, session_factory):
    document_id = upload_one(client, alice, make_collection(client, alice))
    before = client.get(f"{DOCUMENTS}/{document_id}/status", headers=alice).json()

    response = client.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=alice)
    assert response.status_code == 202

    after = client.get(f"{DOCUMENTS}/{document_id}/status", headers=alice).json()
    assert after["status"] == "ready"
    assert after["processing_attempts"] == 2
    assert after["chunk_count"] == before["chunk_count"]
    assert count_rows(session_factory, DocumentPage, uuid.UUID(document_id)) == 2


def test_reprocess_fails_cleanly_when_the_stored_file_is_gone(client, alice):
    document_id = upload_one(client, alice, make_collection(client, alice))
    for path in storage_pdfs(client):
        path.unlink()

    response = client.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=alice)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "source_file_missing"


# ---- Deletion ----


def test_deleting_a_document_keeps_other_documents(client, alice, session_factory):
    collection_id = make_collection(client, alice)
    first = upload_one(client, alice, collection_id, name="one.pdf", pages=["Alpha content."])
    second = upload_one(client, alice, collection_id, name="two.pdf", pages=["Beta content."])
    assert len(storage_pdfs(client)) == 2

    assert client.delete(f"{DOCUMENTS}/{first}", headers=alice).status_code == 204

    assert client.get(f"{DOCUMENTS}/{first}", headers=alice).status_code == 404
    assert client.get(f"{DOCUMENTS}/{second}", headers=alice).json()["status"] == "ready"
    assert len(storage_pdfs(client)) == 1
    assert count_rows(session_factory, Chunk, uuid.UUID(first)) == 0
    assert count_rows(session_factory, DocumentPage, uuid.UUID(first)) == 0
    assert count_rows(session_factory, Chunk, uuid.UUID(second)) >= 1
    collection = client.get(f"{COLLECTIONS}/{collection_id}", headers=alice).json()
    assert collection["document_count"] == 1


def test_deleting_a_collection_removes_its_documents_and_files(client, alice, session_factory):
    collection_id = make_collection(client, alice)
    document_id = upload_one(client, alice, collection_id)
    other_collection = make_collection(client, alice, "Other")
    other_document = upload_one(client, alice, other_collection, pages=["Unrelated text here."])

    assert client.delete(f"{COLLECTIONS}/{collection_id}", headers=alice).status_code == 204

    assert client.get(f"{DOCUMENTS}/{document_id}", headers=alice).status_code == 404
    assert not (client.app.state.settings.storage_dir / collection_id).exists()
    with session_factory() as db:
        remaining = list(db.scalars(select(Document.id)))
    assert remaining == [uuid.UUID(other_document)]
    assert len(storage_pdfs(client)) == 1


# ---- Cross-user isolation ----


def test_other_users_cannot_touch_a_users_documents(client, alice, bob, session_factory):
    collection_id = make_collection(client, alice)
    document_id = upload_one(client, alice, collection_id)

    probes = [
        client.get(f"{COLLECTIONS}/{collection_id}/documents", headers=bob),
        client.get(f"{DOCUMENTS}/{document_id}", headers=bob),
        client.get(f"{DOCUMENTS}/{document_id}/status", headers=bob),
        client.get(f"{DOCUMENTS}/{document_id}/chunks", headers=bob),
        client.post(f"{DOCUMENTS}/{document_id}/reprocess", headers=bob),
        client.delete(f"{DOCUMENTS}/{document_id}", headers=bob),
        upload(client, bob, collection_id, [pdf_file("evil.pdf", ["Injected content."])]),
    ]
    assert [response.status_code for response in probes] == [404] * len(probes)

    still_there = client.get(f"{DOCUMENTS}/{document_id}/status", headers=alice).json()
    assert still_there["status"] == "ready"
    listing = client.get(f"{COLLECTIONS}/{collection_id}/documents", headers=alice).json()
    assert listing["total"] == 1
    assert len(storage_pdfs(client)) == 1
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Document)) == 1


def test_unknown_and_malformed_document_ids(client, alice):
    assert client.get(f"{DOCUMENTS}/{uuid.uuid4()}", headers=alice).status_code == 404
    assert client.get(f"{DOCUMENTS}/{uuid.uuid4()}/status", headers=alice).status_code == 404
    assert client.get(f"{DOCUMENTS}/not-a-uuid", headers=alice).status_code == 422


# ---- API contract ----


def test_openapi_describes_a_multi_file_upload(client):
    schema = client.get("/openapi.json").json()
    operation = schema["paths"]["/api/v1/collections/{collection_id}/documents"]["post"]
    assert "multipart/form-data" in operation["requestBody"]["content"]