
# backend/app/services/attempts.py
"""Quiz attempts: grade a response, store it, and summarise progress. Owner-scoped."""

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.grounding.grading import grade_mcq, grade_short_answer
from app.models import Attempt, Question, User
from app.repositories import attempts as attempts_repo
from app.repositories import collections as collections_repo
from app.repositories import documents as documents_repo
from app.services import questions as questions_service


class InvalidAttemptError(AppError):
    status_code = 422
    code = "invalid_attempt"
    default_message = "The response does not fit this kind of question."


@dataclass(frozen=True, slots=True)
class TopicTotals:
    topic_id: uuid.UUID | None
    topic_name: str | None
    attempts: int
    correct: int


@dataclass(frozen=True, slots=True)
class Progress:
    attempts: int
    correct: int
    questions_attempted: int
    questions_total: int
    topics: list[TopicTotals]


def _require_collection(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
) -> None:
    if collections_repo.get_owned(db, user.id, collection_id) is None:
        raise NotFoundError("Collection not found.")


def submit_attempt(
    db: Session,
    user: User,
    question_id: uuid.UUID,
    *,
    selected_index: int | None,
    response_text: str | None,
) -> tuple[Attempt, Question, str]:
    question, filename = questions_service.get_question(
        db, user, question_id
    )

    text = (response_text or "").strip()

    if question.kind == "mcq":
        if selected_index is None or text:
            raise InvalidAttemptError(
                "Multiple-choice questions need selected_index "
                "(and no response_text)."
            )

        grade = grade_mcq(selected_index, question.correct_index)
        stored_index, stored_text = selected_index, None

    else:
        if selected_index is not None or not text:
            raise InvalidAttemptError(
                "Short-answer questions need response_text "
                "(and no selected_index)."
            )

        grade = grade_short_answer(text, question.answer_text)
        stored_index, stored_text = None, text

    attempt = Attempt(
        collection_id=question.collection_id,
        owner_id=user.id,
        question_id=question.id,
        selected_index=stored_index,
        response_text=stored_text,
        is_correct=grade.correct,
        score=grade.score,
    )

    attempts_repo.add(db, attempt)
    db.commit()
    db.refresh(attempt)

    return attempt, question, filename


def list_attempts(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    *,
    question_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> tuple[list[Attempt], int]:
    _require_collection(db, user, collection_id)

    return attempts_repo.list_for_collection(
        db,
        user.id,
        collection_id,
        question_id=question_id,
        limit=limit,
        offset=offset,
    )


def get_progress(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    document_id: uuid.UUID | None = None,
) -> Progress:
    """Get collection-wide progress or progress for one document."""
    _require_collection(db, user, collection_id)

    rows = attempts_repo.per_topic_totals(
        db, user.id, collection_id, document_id
    )

    rows.sort(key=lambda row: (-row[2], row[1] or ""))

    return Progress(
        attempts=sum(row[2] for row in rows),
        correct=sum(row[3] for row in rows),
        questions_attempted=attempts_repo.distinct_questions_attempted(
            db, user.id, collection_id, document_id
        ),
        questions_total=attempts_repo.question_total(
            db, collection_id, document_id
        ),
        topics=[TopicTotals(*row) for row in rows],
    )


def get_document_progress(
    db: Session,
    user: User,
    document_id: uuid.UUID,
) -> Progress:
    """Get quiz progress for one document owned by the current user."""
    document = documents_repo.get_owned(db, user.id, document_id)

    if document is None:
        raise NotFoundError("Document not found.")

    return get_progress(
        db,
        user,
        document.collection_id,
        document.id,
    )


def reset_progress(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
) -> int:
    _require_collection(db, user, collection_id)

    removed = attempts_repo.delete_for_collection(
        db, user.id, collection_id
    )

    db.commit()

    return removed
