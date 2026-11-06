# backend/app/ingestion/pipeline.py
"""Document ingestion pipeline:
validate -> extract -> chunk (+ sections) -> persist -> embed -> index -> topics.

Properties:
  * The document row is the job state. Only a document in `pending` can be claimed, via one
    conditional UPDATE, so two workers can never process the same document.
  * Every status change is its own short transaction. No database transaction is open while a PDF
    is being read or while chunks are being embedded.
  * Pages, chunks and sections are written in ONE transaction, replacing any old rows, so
    reprocessing never leaves stale or duplicated data and a failure leaves the previous data
    untouched. Replacing the chunks also removes their old vectors (ON DELETE CASCADE).
  * Embedding and indexing run only when an embedder is configured. A failure there (or in the
    topic stage) never loses the stored text: the document ends as `partially_failed` and can be
    reprocessed. The collection index is rebuilt from the database even after an embedding
    failure, so it never keeps vectors of chunks that were replaced.
  * Topics are refreshed last, in their own transaction (idempotent). The document becomes
    `ready` only after that.
  * Failures store only a stage, a stable code and a safe message. Raw exception text is logged
    on the server and never saved or returned.

Limitation: recovery and claiming assume one application process. Multiple server processes would
need a distributed job queue (see the README limitations).
"""

import logging
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.embeddings.base import Embedder, EmbeddingError
from app.ingestion.chunking import PageChunk, chunk_pages
from app.ingestion.errors import IngestionError
from app.ingestion.pdf import extract_pages, inspect_pdf
from app.ingestion.structure import DetectedSection, StructureLimits, extract_structure
from app.models import Chunk, Document, DocumentPage, DocumentStatus
from app.models.enums import IN_PROGRESS_STATUSES
from app.repositories import embeddings as embeddings_repo
from app.repositories import topics as topics_repo
from app.retrieval.faiss_store import CollectionIndexStore
from app.services import retrieval as retrieval_service
from app.services.topics import refresh_collection
from app.storage.files import DocumentStorage

logger = logging.getLogger(__name__)

SessionFactory = sessionmaker[Session]


class _DocumentGoneError(Exception):
    """The document was deleted while it was being processed."""


def _structure_limits(settings: Settings) -> StructureLimits:
    return StructureLimits(
        min_outline_entries=settings.topic_outline_min_entries,
        max_level=settings.topic_max_level,
        min_name_chars=settings.topic_min_name_chars,
        max_name_chars=settings.topic_max_name_chars,
        max_sections=settings.topic_max_sections,
        heading_size_ratio=settings.topic_heading_size_ratio,
    )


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


def _detect_sections(
    path: Path, settings: Settings, extra: dict[str, Any]
) -> tuple[list[DetectedSection], IngestionError | None]:
    """Section detection never fails the document: the error is returned and the text is kept."""
    try:
        sections = extract_structure(
            path,
            timeout_seconds=settings.extraction_timeout_seconds,
            limits=_structure_limits(settings),
        )
        return sections, None
    except IngestionError as error:
        return [], error
    except Exception:
        logger.error("topic_extraction_failed", extra=extra, exc_info=True)
        return [], IngestionError(
            DocumentStatus.EXTRACTING_TOPICS.value,
            "topic_extraction_failed",
            "The text was processed, but the document's sections could not be detected.",
        )


def _persist(
    session_factory: SessionFactory,
    document_id: uuid.UUID,
    page_count: int,
    pages: list[tuple[int, str]],
    chunks: list[PageChunk],
    sections: list[DetectedSection],
) -> None:
    """Replace the document's pages, chunks and sections atomically.

    The status is not changed here: the document stays in `chunking` until embedding starts.
    """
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
                update(Document).where(Document.id == document_id).values(page_count=page_count)
            )
            if result.rowcount == 0:
                db.rollback()
                raise _DocumentGoneError
            topics_repo.replace_sections(db, document_id, sections)
            db.commit()
        except IntegrityError:
            db.rollback()
            if not _exists(db, document_id):
                raise _DocumentGoneError from None
            raise


def _embed_chunks(
    session_factory: SessionFactory, document_id: uuid.UUID, embedder: Embedder
) -> int:
    """Embed the document's chunks (no transaction open) and store the vectors in one commit."""
    with session_factory() as db:
        rows = embeddings_repo.chunks_of_document(db, document_id)
    if not rows:
        return 0
    chunk_ids = [chunk_id for chunk_id, _ in rows]
    vectors = embedder.embed_passages([content for _, content in rows])
    if vectors.ndim != 2 or vectors.shape[0] != len(chunk_ids):
        raise EmbeddingError("The embedding model returned the wrong number of vectors.")

    with session_factory() as db:
        try:
            embeddings_repo.replace_embeddings(
                db, chunk_ids, vectors, model_name=embedder.model_name
            )
            db.commit()
        except IntegrityError:
            db.rollback()
            if not _exists(db, document_id):
                raise _DocumentGoneError from None
            raise
    return len(chunk_ids)


def _embed_and_index(
    session_factory: SessionFactory,
    document_id: uuid.UUID,
    collection_id: uuid.UUID,
    embedder: Embedder | None,
    index_store: CollectionIndexStore | None,
) -> IngestionError | None:
    """Embed the chunks, then rebuild the collection index. Failures are returned, not raised."""
    if embedder is None or index_store is None:
        return None
    extra = {"document_id": str(document_id)}
    error: IngestionError | None = None

    _advance(session_factory, document_id, DocumentStatus.EMBEDDING)
    try:
        count = _embed_chunks(session_factory, document_id, embedder)
        logger.info("chunks_embedded", extra={**extra, "chunks": count})
    except _DocumentGoneError:
        raise
    except Exception:
        logger.error("embedding_failed", extra=extra, exc_info=True)
        error = IngestionError(
            DocumentStatus.EMBEDDING.value,
            "embedding_failed",
            "The text was processed, but embedding failed. Try reprocessing.",
        )

    _advance(session_factory, document_id, DocumentStatus.INDEXING)
    try:
        with session_factory() as db:
            retrieval_service.rebuild_index(db, index_store, embedder, collection_id)
    except Exception:
        logger.error("indexing_failed", extra=extra, exc_info=True)
        error = error or IngestionError(
            DocumentStatus.INDEXING.value,
            "indexing_failed",
            "The text was processed, but the search index could not be updated. "
            "Try reprocessing.",
        )
    return error


def _refresh_topics(
    session_factory: SessionFactory, collection_id: uuid.UUID
) -> IngestionError | None:
    """Refresh the collection's topics in their own transaction.

    A failure is returned (not raised) so the stored text is kept. A vanished collection means
    the document is gone too.
    """
    try:
        with session_factory() as db:
            refresh_collection(db, collection_id)
            db.commit()
    except NotFoundError:
        raise _DocumentGoneError from None
    except Exception:
        logger.error(
            "topic_refresh_failed", extra={"collection_id": str(collection_id)}, exc_info=True
        )
        return IngestionError(
            DocumentStatus.EXTRACTING_TOPICS.value,
            "topic_refresh_failed",
            "The text was processed, but topics could not be updated. Try reprocessing.",
        )
    return None


def _complete(
    session_factory: SessionFactory, document_id: uuid.UUID, error: IngestionError | None
) -> None:
    """Set the final status: ready, or partially_failed when a later stage failed."""
    values: dict[str, Any] = {"processed_at": func.now()}
    if error is None:
        values.update(
            status=DocumentStatus.READY, error_stage=None, error_code=None, error_message=None
        )
    else:
        values.update(
            status=DocumentStatus.PARTIALLY_FAILED,
            error_stage=error.stage[:32],
            error_code=error.code[:64],
            error_message=error.message[:500],
        )
    with session_factory() as db:
        result = db.execute(update(Document).where(Document.id == document_id).values(**values))
        db.commit()
        if result.rowcount == 0:
            raise _DocumentGoneError


def process_document(
    document_id: uuid.UUID,
    *,
    session_factory: SessionFactory,
    settings: Settings,
    embedder: Embedder | None = None,
    index_store: CollectionIndexStore | None = None,
) -> None:
    """Process one pending document. Never raises: outcomes are recorded on the document.

    Without an embedder the embedding and indexing stages are skipped.
    """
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
        # Sections are detected while the status is still `chunking`, so the status never
        # moves backwards when topics are refreshed at the end.
        sections, topic_error = _detect_sections(path, settings, extra)

        _persist(session_factory, document_id, page_count, pages, chunks, sections)

        stage = DocumentStatus.EMBEDDING
        search_error = _embed_and_index(
            session_factory, document_id, collection_id, embedder, index_store
        )

        stage = DocumentStatus.EXTRACTING_TOPICS
        _advance(session_factory, document_id, stage)
        # Always refresh: even when section detection failed, the old sections were replaced
        # by an empty list, so topics must be brought in line with that.
        refresh_error = _refresh_topics(session_factory, collection_id)
        topic_error = topic_error or refresh_error

        error = search_error or topic_error
        _complete(session_factory, document_id, error)
        logger.info(
            "document_processed",
            extra={
                **extra,
                "pages": page_count,
                "chunks": len(chunks),
                "sections": len(sections),
                "final_status": "partially_failed" if error else "ready",
            },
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

    Processing is idempotent (pages, chunks, sections and vectors are replaced atomically and the
    index and topic refresh can be repeated), so redoing a document that a crash interrupted is
    safe. Returns the number of documents queued.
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