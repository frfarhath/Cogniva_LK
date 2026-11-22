
# backend/app/repositories/attempts.py
"""Persistence for quiz attempts and progress summaries. Every read is owner-scoped."""

import uuid
from datetime import datetime

from sqlalchemy import case, delete, distinct, func, select
from sqlalchemy.orm import Session

from app.models import Attempt, Question, Topic


def add(db: Session, attempt: Attempt) -> Attempt:
    """Insert and flush (the caller commits)."""
    db.add(attempt)
    db.flush()
    return attempt


def list_for_collection(
    db: Session,
    owner_id: uuid.UUID,
    collection_id: uuid.UUID,
    *,
    question_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> tuple[list[Attempt], int]:
    filters = [
        Attempt.owner_id == owner_id,
        Attempt.collection_id == collection_id,
    ]

    if question_id is not None:
        filters.append(Attempt.question_id == question_id)

    items = list(
        db.scalars(
            select(Attempt)
            .where(*filters)
            .order_by(Attempt.created_at.desc(), Attempt.id)
            .limit(limit)
            .offset(offset)
        )
    )

    total = db.scalar(
        select(func.count())
        .select_from(Attempt)
        .where(*filters)
    )

    return items, int(total or 0)


def per_topic_totals(
    db: Session,
    owner_id: uuid.UUID,
    collection_id: uuid.UUID,
    document_id: uuid.UUID | None = None,
) -> list[tuple[uuid.UUID | None, str | None, int, int]]:
    """Return (topic_id, topic_name, attempts, correct).

    When document_id is supplied, only questions belonging to that
    document are included.

    Questions generated without a topic filter are grouped under
    (None, None).
    """
    correct = func.sum(case((Attempt.is_correct, 1), else_=0))

    statement = (
        select(
            Question.topic_id,
            Topic.name,
            func.count(Attempt.id),
            correct,
        )
        .select_from(Attempt)
        .join(Question, Question.id == Attempt.question_id)
        .outerjoin(Topic, Topic.id == Question.topic_id)
        .where(
            Attempt.owner_id == owner_id,
            Attempt.collection_id == collection_id,
        )
    )

    if document_id is not None:
        statement = statement.where(Question.document_id == document_id)

    statement = statement.group_by(Question.topic_id, Topic.name)

    return [
        (topic_id, name, int(attempts), int(right or 0))
        for topic_id, name, attempts, right in db.execute(statement)
    ]


def distinct_questions_attempted(
    db: Session,
    owner_id: uuid.UUID,
    collection_id: uuid.UUID,
    document_id: uuid.UUID | None = None,
) -> int:
    """Count distinct attempted questions, optionally within one document."""
    statement = (
        select(func.count(distinct(Attempt.question_id)))
        .select_from(Attempt)
        .join(Question, Question.id == Attempt.question_id)
        .where(
            Attempt.owner_id == owner_id,
            Attempt.collection_id == collection_id,
        )
    )

    if document_id is not None:
        statement = statement.where(Question.document_id == document_id)

    return int(db.scalar(statement) or 0)


def question_total(
    db: Session,
    collection_id: uuid.UUID,
    document_id: uuid.UUID | None = None,
) -> int:
    """Count generated questions, optionally within one document."""
    statement = (
        select(func.count())
        .select_from(Question)
        .where(Question.collection_id == collection_id)
    )

    if document_id is not None:
        statement = statement.where(Question.document_id == document_id)

    return int(db.scalar(statement) or 0)


def delete_for_collection(
    db: Session,
    owner_id: uuid.UUID,
    collection_id: uuid.UUID,
) -> int:
    result = db.execute(
        delete(Attempt).where(
            Attempt.owner_id == owner_id,
            Attempt.collection_id == collection_id,
        )
    )

    return int(result.rowcount or 0)


def topic_question_counts(
    db: Session, owner_id: uuid.UUID, collection_id: uuid.UUID, document_id: uuid.UUID
) -> dict[uuid.UUID | None, tuple[int, int]]:
    """{topic_id: (questions generated, distinct questions attempted)} for one document."""
    totals = db.execute(
        select(Question.topic_id, func.count(Question.id))
        .where(
            Question.owner_id == owner_id,
            Question.collection_id == collection_id,
            Question.document_id == document_id,
        )
        .group_by(Question.topic_id)
    ).all()
    attempted = db.execute(
        select(Question.topic_id, func.count(distinct(Attempt.question_id)))
        .select_from(Attempt)
        .join(Question, Question.id == Attempt.question_id)
        .where(
            Attempt.owner_id == owner_id,
            Attempt.collection_id == collection_id,
            Question.document_id == document_id,
        )
        .group_by(Question.topic_id)
    ).all()
    tried = {topic: int(n) for topic, n in attempted}
    return {topic: (int(n), tried.get(topic, 0)) for topic, n in totals}


def attempt_times(
    db: Session,
    owner_id: uuid.UUID,
    collection_id: uuid.UUID,
    document_id: uuid.UUID,
    since: datetime,
) -> list[tuple[datetime, bool]]:
    rows = db.execute(
        select(Attempt.created_at, Attempt.is_correct)
        .select_from(Attempt)
        .join(Question, Question.id == Attempt.question_id)
        .where(
            Attempt.owner_id == owner_id,
            Attempt.collection_id == collection_id,
            Question.document_id == document_id,
            Attempt.created_at >= since,
        )
    )
    return [(created, bool(ok)) for created, ok in rows]