# backend/app/repositories/documents.py
"""Persistence for documents and chunks. Lookups that cross a trust boundary are owner-scoped."""

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Chunk, Document, DocumentStatus


def get_owned(db: Session, owner_id: uuid.UUID, document_id: uuid.UUID) -> Document | None:
    return db.scalar(
        select(Document).where(Document.id == document_id, Document.owner_id == owner_id)
    )


def get_by_sha256(db: Session, collection_id: uuid.UUID, sha256: str) -> Document | None:
    return db.scalar(
        select(Document).where(Document.collection_id == collection_id, Document.sha256 == sha256)
    )


def add(
    db: Session,
    *,
    collection_id: uuid.UUID,
    owner_id: uuid.UUID,
    original_filename: str,
    stored_filename: str,
    size_bytes: int,
    sha256: str,
) -> Document:
    """Insert a pending document and flush (the caller commits)."""
    document = Document(
        collection_id=collection_id,
        owner_id=owner_id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        content_type="application/pdf",
        size_bytes=size_bytes,
        sha256=sha256,
        status=DocumentStatus.PENDING,
    )
    db.add(document)
    db.flush()
    return document


def list_for_collection(
    db: Session,
    collection_id: uuid.UUID,
    *,
    status: DocumentStatus | None,
    limit: int,
    offset: int,
) -> tuple[list[Document], int]:
    filters = [Document.collection_id == collection_id]
    if status is not None:
        filters.append(Document.status == status)
    items = list(
        db.scalars(
            select(Document)
            .where(*filters)
            .order_by(Document.created_at.desc(), Document.id)
            .limit(limit)
            .offset(offset)
        )
    )
    total = db.scalar(select(func.count()).select_from(Document).where(*filters))
    return items, int(total or 0)


def chunk_count(db: Session, document_id: uuid.UUID) -> int:
    count = db.scalar(
        select(func.count()).select_from(Chunk).where(Chunk.document_id == document_id)
    )
    return int(count or 0)


def list_chunks(
    db: Session,
    document_id: uuid.UUID,
    *,
    page_number: int | None,
    limit: int,
    offset: int,
) -> tuple[list[Chunk], int]:
    filters = [Chunk.document_id == document_id]
    if page_number is not None:
        filters.append(Chunk.page_number == page_number)
    items = list(
        db.scalars(
            select(Chunk).where(*filters).order_by(Chunk.chunk_index).limit(limit).offset(offset)
        )
    )
    total = db.scalar(select(func.count()).select_from(Chunk).where(*filters))
    return items, int(total or 0)


def delete_by_id(db: Session, document_id: uuid.UUID) -> None:
    """Delete a document; the database cascades to its pages and chunks."""
    db.execute(delete(Document).where(Document.id == document_id))