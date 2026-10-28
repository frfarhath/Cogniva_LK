# backend/app/ingestion/pipeline.py
"""Document ingestion pipeline: validate -> extract -> chunk -> persist.

Properties:
  * The document row is the job state. Only a document in `pending` can be claimed, via one
    conditional UPDATE, so two workers can never process the same document.
  * Every status change is its own short transaction. No database transaction is open while a PDF
    is being read.
  * Pages and chunks are written in ONE transaction, replacing any old rows, so reprocessing
    never leaves stale or duplicated data and a failure leaves the previous data untouched.
  * Failures store only a stage, a stable code and a safe message. Raw exception text is logged
    on the server and never saved or returned.
  * Later phases insert embedding, indexing and topic stages before `ready`.

Limitation: recovery and claiming assume one application process. Multiple server processes would
need a distributed job queue (see the README limitations).
"""

import logging
import uuid
from collections.abc import Callable

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.ingestion.chunking import PageChunk, chunk_pages
from app.ingestion.errors import IngestionError
from app.ingestion.pdf import extract_pages, inspect_pdf
from app.models import Chunk, Document, DocumentPage, DocumentStatus
from app.storage.files import DocumentStorage

logger = logging.getLogger(__name__)

SessionFactory = sessionmaker[Session]

IN_PROGRESS_STATUSES = (
    DocumentStatus.VALIDATING,
    DocumentStatus.EXTRACTING,
    DocumentStatus.CHUNKING,
    DocumentStatus.EMBEDDING,
    DocumentStatus.INDEXING,
    DocumentStatus.EXTRACTING_TOPICS,
)
TERMINAL_STATUSES = (
    DocumentStatus.READY,
    DocumentStatus.PARTIALLY_FAILED,
    DocumentStatus.FAILED,
)


class _DocumentGoneError(Exception):
    """The document was deleted while it was being processed."""


def _begin(session_factory: SessionFactory, document_id: uuid.UUID) -> bool:
    """Claim a pending document. Returns False if it is missing or already claimed."""
    with session_factory() as db:
        result = db.execute(
            update(Document)
            .where(Document.id == document_id, Document.status == DocumentStatus.PENDING)
            .values(
                status=DocumentStatus.VALIDATING,
                processing_attempts=Document.processing_attempts + 1,
                error_stage=None,
                error_code=None,
                error_message=None,
            )
        )
        db.commit()
        return result.rowcount > 0


def _advance(
    session_factory: SessionFactory, document_id: uuid.UUID, status: DocumentStatus
) -> None:
    with session_factory() as db:
        result = db.execute(
            update(Document).where(Document.id == document_id).values(status=status)
        )
        db.commit()
        if result.rowcount == 0:
            raise _DocumentGoneError


def _fail(
    session_factory: SessionFactory, document_id: uuid.UUID, stage: str, code: str, message: str
) -> None:
    try:
        with session_factory() as db:
            db.execute(
                update(Document)
                .where(Document.id == document_id)
                .values(
                    status=DocumentStatus.FAILED,
                    error_stage=stage[:32],
                    error_code=code[:64],
                    error_message=message[:500],
                )
            )
            db.commit()
    except Exception:
        logger.error(
            "could_not_record_failure", extra={"document_id": str(document_id)}, exc_info=True
        )


def _exists(db: Session, document_id: uuid.UUID) -> bool:
    count = db.scalar(select(func.count()).select_from(Document).where(Document.id == document_id))
    return bool(count)


def _persist(
    session_factory: SessionFactory,
    document_id: uuid.UUID,
    page_count: int,
    pages: list[tuple[int, str]],
    chunks: list[PageChunk],
) -> None:
    """Replace the document's pages and chunks and mark it ready, atomically."""
    with session_factory() as db:
        try:
            db.execute(delete(Chunk).where(Chunk.document_id == document_id))
            db.execute(delete(DocumentPage).where(DocumentPage.document_id == document_id))
            db.add_all(
                DocumentPage(
                    document_id=document_id,
                    page_number=number,
                    content=text,
                    char_count=len(text),
                    extraction_method="text",
                )
                for number, text in pages
            )
            db.flush()  # pages must exist before chunks reference them
            db.add_all(
                Chunk(
                    document_id=document_id,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    char_count=len(chunk.content),
                )
                for chunk in chunks
            )
            result = db.execute(
                update(Document)
                .where(Document.id == document_id)
                .values(
                    status=DocumentStatus.READY,
                    page_count=page_count,
                    processed_at=func.now(),
                    error_stage=None,
                    error_code=None,
                    error_message=None,
                )
            )
            if result.rowcount == 0:
                db.rollback()
                raise _DocumentGoneError
            db.commit()
        except IntegrityError:
            db.rollback()
            if not _exists(db, document_id):
                raise _DocumentGoneError from None
            raise


def process_document(
    document_id: uuid.UUID, *, session_factory: SessionFactory, settings: Settings
) -> None:
    """Process one pending document. Never raises: outcomes are recorded on the document."""
    extra = {"document_id": str(document_id)}
    with session_factory() as db:
        row = db.execute(
            select(Document.collection_id, Document.stored_filename).where(
                Document.id == document_id
            )
        ).one_or_none()
    if row is None:
        logger.info("document_missing_before_processing", extra=extra)
        return
    collection_id, stored_filename = row

    if not _begin(session_factory, document_id):
        logger.info("document_not_pending_skipped", extra=extra)
        return

    stage = DocumentStatus.VALIDATING
    try:
        storage = DocumentStorage(settings.storage_dir)
        path = storage.document_path(collection_id, stored_filename)
        if not path.is_file():
            raise IngestionError(
                stage.value,
                "file_missing",
                "The stored file is missing. Upload the document again.",
            )
        page_count = inspect_pdf(path, max_pages=settings.max_pdf_pages)

        stage = DocumentStatus.EXTRACTING
        _advance(session_factory, document_id, stage)
        pages = extract_pages(
            path,
            timeout_seconds=settings.extraction_timeout_seconds,
            max_chars=settings.max_extracted_chars,
        )
        if not any(text for _, text in pages):
            raise IngestionError(
                stage.value,
                "no_extractable_text",
                "No text could be extracted. The PDF may contain only scanned images, "
                "and OCR is not enabled.",
            )

        stage = DocumentStatus.CHUNKING
        _advance(session_factory, document_id, stage)
        chunks = chunk_pages(
            pages, chunk_size=settings.chunk_size, overlap=settings.chunk_overlap
        )
        if not chunks:
            raise IngestionError(
                stage.value, "no_chunks", "The document did not contain enough usable text."
            )

        _persist(session_factory, document_id, page_count, pages, chunks)
        logger.info(
            "document_processed",
            extra={**extra, "pages": page_count, "chunks": len(chunks)},
        )
    except _DocumentGoneError:
        logger.info("document_deleted_during_processing", extra=extra)
    except IngestionError as error:
        logger.info(
            "document_processing_rejected",
            extra={**extra, "stage": error.stage, "error_code": error.code},
        )
        _fail(session_factory, document_id, error.stage, error.code, error.message)
    except Exception:
        logger.error(
            "document_processing_failed", extra={**extra, "stage": stage.value}, exc_info=True
        )
        _fail(
            session_factory,
            document_id,
            stage.value,
            "internal_error",
            "Processing failed unexpectedly. Try reprocessing the document.",
        )


def recover_unfinished_documents(
    session_factory: SessionFactory, submit: Callable[[uuid.UUID], None]
) -> int:
    """At startup: reset documents stuck in an in-progress state and queue every pending one.

    Processing is idempotent (pages and chunks are replaced atomically), so redoing a document
    that a crash interrupted is safe. Returns the number of documents queued.
    """
    with session_factory() as db:
        db.execute(
            update(Document)
            .where(Document.status.in_(IN_PROGRESS_STATUSES))
            .values(status=DocumentStatus.PENDING)
        )
        db.commit()
        pending_ids = list(
            db.scalars(
                select(Document.id)
                .where(Document.status == DocumentStatus.PENDING)
                .order_by(Document.created_at, Document.id)
            )
        )
    for document_id in pending_ids:
        submit(document_id)
    return len(pending_ids)