# backend/app/services/documents.py
"""Document upload, inspection, reprocessing and deletion. Everything is owner-scoped."""

import logging
import unicodedata
import uuid
from dataclasses import dataclass
from typing import BinaryIO, Literal, Protocol

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, PayloadTooLargeError
from app.embeddings.base import Embedder
from app.ingestion.runner import JobRunner
from app.models import Chunk, Document, DocumentStatus, User
from app.models.enums import TERMINAL_STATUSES
from app.repositories import collections as collections_repo
from app.repositories import documents as documents_repo
from app.retrieval.faiss_store import CollectionIndexStore
from app.services import retrieval as retrieval_service
from app.services import topics as topics_service
from app.storage.files import DocumentStorage, StagedFile, UploadTooLargeError

logger = logging.getLogger(__name__)

MAX_FILENAME_LENGTH = 255
# The declared type comes from the client and is NOT trusted; the %PDF- signature check is what
# actually decides. We only refuse types that are clearly something else.
ALLOWED_CONTENT_TYPES = frozenset(
    {"application/pdf", "application/x-pdf", "application/octet-stream", "binary/octet-stream"}
)


class TooManyFilesError(PayloadTooLargeError):
    code = "too_many_files"
    default_message = "Too many files in one request."


class DocumentBusyError(ConflictError):
    code = "document_busy"
    default_message = "The document is still being processed. Try again when it has finished."


class SourceFileMissingError(ConflictError):
    code = "source_file_missing"
    default_message = "The original file is no longer stored. Upload the document again."


class UploadLike(Protocol):
    """What the service needs from an uploaded file (satisfied by FastAPI's UploadFile)."""

    filename: str | None
    content_type: str | None
    file: BinaryIO


@dataclass(frozen=True, slots=True)
class UploadOutcome:
    filename: str
    outcome: Literal["accepted", "duplicate", "rejected"]
    document_id: uuid.UUID | None = None
    error_code: str | None = None
    message: str | None = None


def sanitize_filename(raw: str | None) -> str:
    """A safe display name: no directories, no control characters, at most 255 characters.

    The result is only ever shown to users. It is never used to build a filesystem path.
    """
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if unicodedata.category(ch) != "Cc").strip()
    if len(name) > MAX_FILENAME_LENGTH:
        keep_extension = name.lower().endswith(".pdf")
        name = name[: MAX_FILENAME_LENGTH - 4] + ".pdf" if keep_extension else name[:255]
    return name


def _rejected(filename: str, code: str, message: str) -> UploadOutcome:
    return UploadOutcome(filename, "rejected", error_code=code, message=message)


def _duplicate(filename: str, existing: Document) -> UploadOutcome:
    return UploadOutcome(
        filename,
        "duplicate",
        document_id=existing.id,
        message="This file is already in the collection.",
    )


def _require_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    document = documents_repo.get_owned(db, user.id, document_id)
    if document is None:
        raise NotFoundError("Document not found.")
    return document


def _store_staged(
    db: Session,
    *,
    collection_id: uuid.UUID,
    owner_id: uuid.UUID,
    filename: str,
    staged: StagedFile,
    storage: DocumentStorage,
) -> UploadOutcome:
    """Validate a fully staged upload, then move it into place and create its row."""
    if staged.size_bytes == 0:
        return _rejected(filename, "empty_file", "The file is empty.")
    if b"%PDF-" not in staged.head:
        return _rejected(filename, "not_a_pdf", "The file content is not a PDF.")

    existing = documents_repo.get_by_sha256(db, collection_id, staged.sha256)
    if existing is not None:
        return _duplicate(filename, existing)

    stored_filename = f"{uuid.uuid4().hex}.pdf"
    storage.promote(staged, collection_id, stored_filename)
    try:
        document = documents_repo.add(
            db,
            collection_id=collection_id,
            owner_id=owner_id,
            original_filename=filename,
            stored_filename=stored_filename,
            size_bytes=staged.size_bytes,
            sha256=staged.sha256,
        )
        db.commit()
    except IntegrityError:
        # Another request stored the same file first. Undo ours and report the duplicate.
        db.rollback()
        storage.delete_document_file(collection_id, stored_filename)
        existing = documents_repo.get_by_sha256(db, collection_id, staged.sha256)
        if existing is None:
            raise
        return _duplicate(filename, existing)
    except Exception:
        db.rollback()
        storage.delete_document_file(collection_id, stored_filename)
        raise
    return UploadOutcome(filename, "accepted", document_id=document.id)


def _ingest_one(
    db: Session,
    *,
    collection_id: uuid.UUID,
    owner_id: uuid.UUID,
    upload: UploadLike,
    storage: DocumentStorage,
    runner: JobRunner,
    settings: Settings,
) -> UploadOutcome:
    filename = sanitize_filename(upload.filename)
    shown = filename or "(unnamed)"

    if not filename.lower().endswith(".pdf"):
        return _rejected(shown, "unsupported_file_type", "Only .pdf files are accepted.")
    declared_type = (upload.content_type or "").split(";", 1)[0].strip().lower()
    if declared_type and declared_type not in ALLOWED_CONTENT_TYPES:
        return _rejected(
            shown,
            "unsupported_content_type",
            f"The content type {declared_type[:60]!r} is not accepted for PDFs.",
        )

    try:
        staged = storage.stage_upload(upload.file, max_bytes=settings.max_upload_size_bytes)
    except UploadTooLargeError:
        return _rejected(
            shown,
            "file_too_large",
            f"The file exceeds the {settings.max_upload_size_mb} MB limit.",
        )

    try:
        outcome = _store_staged(
            db,
            collection_id=collection_id,
            owner_id=owner_id,
            filename=filename,
            staged=staged,
            storage=storage,
        )
    finally:
        storage.discard(staged.path)  # no-op when the file was moved into place

    if outcome.outcome == "accepted" and outcome.document_id is not None:
        runner.submit(outcome.document_id)  # after the commit, so the worker can see the row
    return outcome


def upload_documents(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    uploads: list[UploadLike],
    *,
    storage: DocumentStorage,
    runner: JobRunner,
    settings: Settings,
) -> list[UploadOutcome]:
    """Store each valid PDF and queue it for processing. One bad file never blocks the others."""
    collection = collections_repo.get_owned(db, user.id, collection_id)
    if collection is None:
        raise NotFoundError("Collection not found.")
    if len(uploads) > settings.max_files_per_upload:
        raise TooManyFilesError(
            f"At most {settings.max_files_per_upload} files can be uploaded per request."
        )
    owner_id = collection.owner_id
    return [
        _ingest_one(
            db,
            collection_id=collection_id,
            owner_id=owner_id,
            upload=upload,
            storage=storage,
            runner=runner,
            settings=settings,
        )
        for upload in uploads
    ]


def list_documents(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    *,
    status: DocumentStatus | None,
    limit: int,
    offset: int,
) -> tuple[list[Document], int]:
    if collections_repo.get_owned(db, user.id, collection_id) is None:
        raise NotFoundError("Collection not found.")
    return documents_repo.list_for_collection(
        db, collection_id, status=status, limit=limit, offset=offset
    )


def get_document(db: Session, user: User, document_id: uuid.UUID) -> tuple[Document, int]:
    document = _require_document(db, user, document_id)
    return document, documents_repo.chunk_count(db, document.id)


def list_chunks(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    *,
    page_number: int | None,
    limit: int,
    offset: int,
) -> tuple[list[Chunk], int]:
    document = _require_document(db, user, document_id)
    return documents_repo.list_chunks(
        db, document.id, page_number=page_number, limit=limit, offset=offset
    )


def reprocess_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    *,
    storage: DocumentStorage,
    runner: JobRunner,
) -> Document:
    """Queue a finished (or failed) document for processing again."""
    document = _require_document(db, user, document_id)
    if document.status not in TERMINAL_STATUSES:
        raise DocumentBusyError()
    source = storage.document_path(document.collection_id, document.stored_filename)
    if not source.is_file():
        raise SourceFileMissingError()

    # One conditional UPDATE decides the winner if two reprocess calls arrive together.
    result = db.execute(
        update(Document)
        .where(Document.id == document.id, Document.status.in_(TERMINAL_STATUSES))
        .values(
            status=DocumentStatus.PENDING, error_stage=None, error_code=None, error_message=None
        )
    )
    if result.rowcount == 0:
        db.rollback()
        raise DocumentBusyError()
    db.commit()
    runner.submit(document.id)
    db.refresh(document)
    return document


def delete_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    *,
    storage: DocumentStorage,
    index_store: CollectionIndexStore | None = None,
    embedder: Embedder | None = None,
) -> None:
    """Delete one document, its pages, chunks, vectors and stored file.

    The database commit comes first. The search index is rebuilt afterwards (best effort), and
    search ignores hits for chunks that no longer exist in the meantime.
    """
    document = _require_document(db, user, document_id)
    collection_id, stored_filename = document.collection_id, document.stored_filename
    documents_repo.delete_by_id(db, document.id)
    topics_service.refresh_collection(db, collection_id)  # drops topics no section uses now
    db.commit()
    storage.delete_document_file(collection_id, stored_filename)
    if index_store is not None:
        retrieval_service.refresh_index_best_effort(db, index_store, embedder, collection_id)