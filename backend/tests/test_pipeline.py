# backend/tests/test_pipeline.py
"""The ingestion pipeline against real (generated) PDFs and an in-memory database."""

import uuid

import pytest
from sqlalchemy import delete, func, select

from app.ingestion.pipeline import process_document, recover_unfinished_documents
from app.models import Chunk, Collection, Document, DocumentPage, DocumentStatus, User
from app.storage.files import DocumentStorage
from tests.pdf_factory import make_encrypted_pdf, make_pdf


@pytest.fixture
def seed(session_factory, settings):
    """Insert a user, collection and document row (and optionally the stored file)."""
    storage = DocumentStorage(settings.storage_dir)
    counter = {"n": 0}

    def _seed(data: bytes | None, *, status: DocumentStatus = DocumentStatus.PENDING) -> uuid.UUID:
        counter["n"] += 1
        n = counter["n"]
        with session_factory() as db:
            user = User(clerk_user_id=f"user_{n}")
            db.add(user)
            db.flush()
            collection = Collection(owner_id=user.id, name=f"collection {n}")
            db.add(collection)
            db.flush()
            stored_filename = f"{uuid.uuid4().hex}.pdf"
            document = Document(
                collection_id=collection.id,
                owner_id=user.id,
                original_filename="notes.pdf",
                stored_filename=stored_filename,
                content_type="application/pdf",
                size_bytes=len(data or b""),
                sha256=f"{n:064x}",
                status=status,
            )
            db.add(document)
            db.commit()
            if data is not None:
                path = storage.document_path(collection.id, stored_filename)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            return document.id

    return _seed


def run(document_id, session_factory, settings):
    process_document(document_id, session_factory=session_factory, settings=settings)


def load(session_factory, document_id) -> Document:
    with session_factory() as db:
        return db.get(Document, document_id)


def count(session_factory, model, document_id) -> int:
    with session_factory() as db:
        return db.scalar(
            select(func.count()).select_from(model).where(model.document_id == document_id)
        )


def chunks_of(session_factory, document_id) -> list[Chunk]:
    with session_factory() as db:
        return list(
            db.scalars(
                select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.chunk_index)
            )
        )


def test_happy_path_extracts_pages_and_chunks(seed, session_factory, settings):
    document_id = seed(
        make_pdf(["Mitochondria produce energy for the cell.", "Photosynthesis uses sunlight."])
    )
    run(document_id, session_factory, settings)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.READY
    assert document.page_count == 2
    assert document.processing_attempts == 1
    assert document.processed_at is not None
    assert document.error_code is None
    assert count(session_factory, DocumentPage, document_id) == 2
    assert count(session_factory, Chunk, document_id) == 2


def test_chunks_keep_page_provenance(seed, session_factory, settings):
    document_id = seed(
        make_pdf(["Mitochondria produce energy for the cell.", "Photosynthesis uses sunlight."])
    )
    run(document_id, session_factory, settings)

    pages_by_word = {
        word: chunk.page_number
        for chunk in chunks_of(session_factory, document_id)
        for word in ("Mitochondria", "Photosynthesis")
        if word in chunk.content
    }
    assert pages_by_word == {"Mitochondria": 1, "Photosynthesis": 2}


def test_small_chunk_size_produces_bounded_sequential_chunks(seed, session_factory, settings):
    small = settings.model_copy(update={"chunk_size": 200, "chunk_overlap": 30})
    text = " ".join(f"term{i}" for i in range(250))
    document_id = seed(make_pdf([text]))
    run(document_id, session_factory, small)

    chunks = chunks_of(session_factory, document_id)
    assert len(chunks) > 3
    assert all(chunk.char_count <= 200 for chunk in chunks)
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert {chunk.page_number for chunk in chunks} == {1}


def test_reprocessing_replaces_data_without_duplicates(seed, session_factory, settings):
    document_id = seed(make_pdf(["Ribosomes build proteins in the cell."]))
    run(document_id, session_factory, settings)
    first_chunks = count(session_factory, Chunk, document_id)

    with session_factory() as db:
        document = db.get(Document, document_id)
        document.status = DocumentStatus.PENDING
        db.commit()
    run(document_id, session_factory, settings)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.READY
    assert document.processing_attempts == 2
    assert count(session_factory, Chunk, document_id) == first_chunks
    assert count(session_factory, DocumentPage, document_id) == 1


def test_only_pending_documents_are_processed(seed, session_factory, settings):
    document_id = seed(make_pdf(["Some readable content here."]), status=DocumentStatus.READY)
    run(document_id, session_factory, settings)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.READY
    assert document.processing_attempts == 0
    assert count(session_factory, Chunk, document_id) == 0


def test_password_protected_pdf_fails_with_clear_code(seed, session_factory, settings):
    try:
        data = make_encrypted_pdf()
    except Exception as exc:  # depends on the installed PyMuPDF build
        pytest.skip(f"Could not create an encrypted PDF: {exc}")
    document_id = seed(data)
    run(document_id, session_factory, settings)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_stage == "validating"
    assert document.error_code == "password_protected"
    assert count(session_factory, DocumentPage, document_id) == 0


def test_pdf_without_text_fails(seed, session_factory, settings):
    document_id = seed(make_pdf(["", ""]))
    run(document_id, session_factory, settings)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_stage == "extracting"
    assert document.error_code == "no_extractable_text"
    assert count(session_factory, Chunk, document_id) == 0


def test_corrupt_pdf_fails_cleanly(seed, session_factory, settings):
    document_id = seed(b"%PDF-1.4\nthis is definitely not a real pdf\n")
    run(document_id, session_factory, settings)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_code in {"corrupt_pdf", "empty_pdf", "no_extractable_text"}
    assert count(session_factory, Chunk, document_id) == 0


def test_too_many_pages_fails(seed, session_factory, settings):
    limited = settings.model_copy(update={"max_pdf_pages": 2})
    document_id = seed(make_pdf(["page one text", "page two text", "page three text"]))
    run(document_id, session_factory, limited)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_code == "too_many_pages"


def test_extraction_timeout_fails(seed, session_factory, settings):
    impatient = settings.model_copy(update={"extraction_timeout_seconds": -1})
    document_id = seed(make_pdf(["Enough readable text on this page."]))
    run(document_id, session_factory, impatient)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_code == "extraction_timeout"


def test_text_size_limit_fails(seed, session_factory, settings):
    tiny = settings.model_copy(update={"max_extracted_chars": 10})
    document_id = seed(make_pdf(["This page has more than ten characters of text."]))
    run(document_id, session_factory, tiny)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_code == "text_too_large"


def test_missing_file_fails(seed, session_factory, settings):
    document_id = seed(None)
    run(document_id, session_factory, settings)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_code == "file_missing"


def test_unexpected_error_is_recorded_without_leaking_details(
    seed, session_factory, settings, monkeypatch
):
    def boom(*_args, **_kwargs):
        raise RuntimeError("secret detail at /private/server/path")

    monkeypatch.setattr("app.ingestion.pipeline.extract_pages", boom)
    document_id = seed(make_pdf(["Readable content for the test."]))
    run(document_id, session_factory, settings)

    document = load(session_factory, document_id)
    assert document.status == DocumentStatus.FAILED
    assert document.error_code == "internal_error"
    assert document.error_stage == "extracting"
    assert "secret detail" not in (document.error_message or "")
    assert "/private" not in (document.error_message or "")


def test_unknown_document_is_ignored(session_factory, settings):
    run(uuid.uuid4(), session_factory, settings)  # must not raise


def test_document_deleted_during_processing_leaves_nothing_behind(
    seed, session_factory, settings, monkeypatch
):
    document_id = seed(make_pdf(["Readable content for the test."]))

    def delete_then_return_pages(*_args, **_kwargs):
        with session_factory() as db:
            db.execute(delete(Document).where(Document.id == document_id))
            db.commit()
        return [(1, "Some text that is long enough to become a chunk.")]

    monkeypatch.setattr("app.ingestion.pipeline.extract_pages", delete_then_return_pages)
    run(document_id, session_factory, settings)  # must not raise

    assert load(session_factory, document_id) is None
    assert count(session_factory, DocumentPage, document_id) == 0
    assert count(session_factory, Chunk, document_id) == 0


def test_recovery_requeues_interrupted_and_pending_documents(seed, session_factory):
    interrupted = [
        seed(None, status=DocumentStatus.EXTRACTING),
        seed(None, status=DocumentStatus.CHUNKING),
    ]
    pending = seed(None, status=DocumentStatus.PENDING)
    ready = seed(None, status=DocumentStatus.READY)
    failed = seed(None, status=DocumentStatus.FAILED)

    submitted: list[uuid.UUID] = []
    queued = recover_unfinished_documents(session_factory, submitted.append)

    assert queued == 3
    assert set(submitted) == {*interrupted, pending}
    assert all(
        load(session_factory, doc_id).status == DocumentStatus.PENDING
        for doc_id in (*interrupted, pending)
    )
    assert load(session_factory, ready).status == DocumentStatus.READY
    assert load(session_factory, failed).status == DocumentStatus.FAILED