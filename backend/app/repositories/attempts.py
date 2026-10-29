# backend/app/repositories/attempts.py
"""Persistence for quiz attempts and progress summaries. Every read is owner-scoped."""

import uuid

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
    filters = [Attempt.owner_id == owner_id, Attempt.collection_id == collection_id]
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
    total = db.scalar(select(func.count()).select_from(Attempt).where(*filters))
    return items, int(total or 0)


def per_topic_totals(
    db: Session, owner_id: uuid.UUID, collection_id: uuid.UUID
) -> list[tuple[uuid.UUID | None, str | None, int, int]]:
    """(topic_id, topic_name, attempts, correct) grouped by the question's topic.

    Questions generated without a topic filter have no topic: they group under (None, None).
    """
    correct = func.sum(case((Attempt.is_correct, 1), else_=0))
    statement = (
        select(Question.topic_id, Topic.name, func.count(Attempt.id), correct)
        .select_from(Attempt)
        .join(Question, Question.id == Attempt.question_id)
        .outerjoin(Topic, Topic.id == Question.topic_id)
        .where(Attempt.owner_id == owner_id, Attempt.collection_id == collection_id)
        .group_by(Question.topic_id, Topic.name)
    )
    return [
        (topic_id, name, int(attempts), int(right or 0))
        for topic_id, name, attempts, right in db.execute(statement)
    ]


def distinct_questions_attempted(
    db: Session, owner_id: uuid.UUID, collection_id: uuid.UUID
) -> int:
    count = db.scalar(
        select(func.count(distinct(Attempt.question_id))).where(
            Attempt.owner_id == owner_id, Attempt.collection_id == collection_id
        )
    )
    return int(count or 0)


def question_total(db: Session, collection_id: uuid.UUID) -> int:
    count = db.scalar(
        select(func.count()).select_from(Question).where(Question.collection_id == collection_id)
    )
    return int(count or 0)


def delete_for_collection(db: Session, owner_id: uuid.UUID, collection_id: uuid.UUID) -> int:
    result = db.execute(
        delete(Attempt).where(Attempt.owner_id == owner_id, Attempt.collection_id == collection_id)
    )
    return int(result.rowcount or 0)