# backend/app/repositories/stats.py
"""Aggregate counts for the study dashboard. Every query is owner- or collection-scoped."""

import uuid

from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from app.models import Attempt, ChatMessage, Chunk, Document, Question, Topic


def documents_of(db: Session, collection_id: uuid.UUID, *, limit: int = 500) -> list[Document]:
    return list(
        db.scalars(
            select(Document)
            .where(Document.collection_id == collection_id)
            .order_by(Document.created_at, Document.id)
            .limit(limit)
        )
    )


def chunk_counts(
    db: Session, collection_id: uuid.UUID, *, document_id: uuid.UUID | None = None
) -> dict[uuid.UUID, int]:
    statement = (
        select(Chunk.document_id, func.count(Chunk.id))
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.collection_id == collection_id)
        .group_by(Chunk.document_id)
    )
    if document_id is not None:
        statement = statement.where(Chunk.document_id == document_id)
    return {doc: int(n) for doc, n in db.execute(statement)}


def question_counts(
    db: Session,
    owner_id: uuid.UUID,
    collection_id: uuid.UUID,
    *,
    document_id: uuid.UUID | None = None,
) -> dict[uuid.UUID, dict[str, int]]:
    """{document_id: {kind: count}}."""
    statement = (
        select(Question.document_id, Question.kind, func.count(Question.id))
        .where(Question.owner_id == owner_id, Question.collection_id == collection_id)
        .group_by(Question.document_id, Question.kind)
    )
    if document_id is not None:
        statement = statement.where(Question.document_id == document_id)
    result: dict[uuid.UUID, dict[str, int]] = {}
    for doc, kind, n in db.execute(statement):
        result.setdefault(doc, {})[kind] = int(n)
    return result


def attempt_totals(
    db: Session,
    owner_id: uuid.UUID,
    collection_id: uuid.UUID,
    *,
    document_id: uuid.UUID | None = None,
) -> dict[uuid.UUID, tuple[int, int, int]]:
    """{document_id: (attempts, correct, distinct questions attempted)}."""
    correct = func.sum(case((Attempt.is_correct, 1), else_=0))
    statement = (
        select(
            Question.document_id,
            func.count(Attempt.id),
            correct,
            func.count(distinct(Attempt.question_id)),
        )
        .select_from(Attempt)
        .join(Question, Question.id == Attempt.question_id)
        .where(Attempt.owner_id == owner_id, Attempt.collection_id == collection_id)
        .group_by(Question.document_id)
    )
    if document_id is not None:
        statement = statement.where(Question.document_id == document_id)
    return {
        doc: (int(n), int(right or 0), int(attempted))
        for doc, n, right, attempted in db.execute(statement)
    }


def message_counts(
    db: Session,
    owner_id: uuid.UUID,
    collection_id: uuid.UUID,
    *,
    document_id: uuid.UUID | None = None,
) -> dict[uuid.UUID, int]:
    """Questions asked in chat (user messages) per document."""
    statement = (
        select(ChatMessage.document_id, func.count(ChatMessage.id))
        .where(
            ChatMessage.owner_id == owner_id,
            ChatMessage.collection_id == collection_id,
            ChatMessage.role == "user",
        )
        .group_by(ChatMessage.document_id)
    )
    if document_id is not None:
        statement = statement.where(ChatMessage.document_id == document_id)
    return {doc: int(n) for doc, n in db.execute(statement)}


def topic_total(db: Session, collection_id: uuid.UUID) -> int:
    count = db.scalar(
        select(func.count()).select_from(Topic).where(Topic.collection_id == collection_id)
    )
    return int(count or 0)
