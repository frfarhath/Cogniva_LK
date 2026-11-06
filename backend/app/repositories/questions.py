# backend/app/repositories/questions.py
"""Persistence for generated questions and the chunks they are generated from."""

import uuid
from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from typing import Any

from sqlalchemy import Row, delete, func, select
from sqlalchemy.orm import Session

from app.models import Chunk, Document, DocumentStatus, Question

# Documents whose text is stored: fully processed, or text kept after a later stage failed.
USABLE_STATUSES = (DocumentStatus.READY, DocumentStatus.PARTIALLY_FAILED)


def candidate_chunks(
    db: Session,
    collection_id: uuid.UUID,
    *,
    document_id: uuid.UUID | None,
    allowed_chunk_ids: AbstractSet[uuid.UUID] | None,
    min_chars: int,
    limit: int,
) -> list[Row[Any]]:
    """A random sample of chunks long enough to ask about.

    Fixed: the sample used to be the FIRST `limit` chunks in document order, so in a big
    collection questions only ever came from the start of the oldest documents.
    """
    statement = (
        select(
            Chunk.id.label("chunk_id"),
            Chunk.document_id.label("document_id"),
            Document.original_filename.label("document_filename"),
            Chunk.page_number.label("page_number"),
            Chunk.content.label("content"),
        )
        .join(Document, Document.id == Chunk.document_id)
        .where(
            Document.collection_id == collection_id,
            Document.status.in_(USABLE_STATUSES),
            Chunk.char_count >= min_chars,
        )
        .order_by(func.random())
        .limit(limit)
    )
    if document_id is not None:
        statement = statement.where(Document.id == document_id)
    if allowed_chunk_ids is not None:
        statement = statement.where(Chunk.id.in_(list(allowed_chunk_ids)))
    return list(db.execute(statement).all())


def used_chunk_ids(db: Session, collection_id: uuid.UUID) -> set[uuid.UUID]:
    rows = db.scalars(
        select(Question.chunk_id).where(
            Question.collection_id == collection_id, Question.chunk_id.is_not(None)
        )
    )
    return set(rows)


def existing_fingerprints(
    db: Session, collection_id: uuid.UUID, fingerprints: Sequence[str]
) -> set[str]:
    if not fingerprints:
        return set()
    rows = db.scalars(
        select(Question.fingerprint).where(
            Question.collection_id == collection_id,
            Question.fingerprint.in_(list(fingerprints)),
        )
    )
    return set(rows)


def recent_texts(
    db: Session,
    collection_id: uuid.UUID,
    *,
    document_id: uuid.UUID | None = None,
    limit: int = 200,
) -> list[str]:
    """The newest question texts, used for near-duplicate checks and the "avoid" prompt."""
    statement = (
        select(Question.question_text)
        .where(Question.collection_id == collection_id)
        .order_by(Question.created_at.desc(), Question.id)
        .limit(limit)
    )
    if document_id is not None:
        statement = statement.where(Question.document_id == document_id)
    return list(db.scalars(statement))


def add_all(db: Session, questions: Sequence[Question]) -> None:
    """Insert and flush (the caller commits)."""
    db.add_all(questions)
    db.flush()


def _with_filename():
    return select(Question, Document.original_filename).join(
        Document, Document.id == Question.document_id
    )


def get_owned(
    db: Session, owner_id: uuid.UUID, question_id: uuid.UUID
) -> tuple[Question, str] | None:
    row = db.execute(
        _with_filename().where(Question.id == question_id, Question.owner_id == owner_id)
    ).one_or_none()
    return (row[0], row[1]) if row is not None else None


def list_for_collection(
    db: Session,
    collection_id: uuid.UUID,
    *,
    kind: str | None,
    document_id: uuid.UUID | None,
    topic_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> tuple[list[tuple[Question, str]], int]:
    filters = [Question.collection_id == collection_id]
    if kind is not None:
        filters.append(Question.kind == kind)
    if document_id is not None:
        filters.append(Question.document_id == document_id)
    if topic_id is not None:
        filters.append(Question.topic_id == topic_id)
    statement = (
        _with_filename()
        .where(*filters)
        .order_by(Question.created_at.desc(), Question.id)
        .limit(limit)
        .offset(offset)
    )
    items = [(row[0], row[1]) for row in db.execute(statement).all()]
    total = db.scalar(select(func.count()).select_from(Question).where(*filters))
    return items, int(total or 0)


def delete_by_id(db: Session, question_id: uuid.UUID) -> None:
    db.execute(delete(Question).where(Question.id == question_id))


def delete_for_document(db: Session, owner_id: uuid.UUID, document_id: uuid.UUID) -> int:
    """Delete one document's generated questions; the database cascades to their attempts."""
    result = db.execute(
        delete(Question).where(Question.owner_id == owner_id, Question.document_id == document_id)
    )
    return int(result.rowcount or 0)
