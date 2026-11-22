
# backend/app/services/attempts.py
"""Quiz attempts: grade a response, store it, and summarise progress. Owner-scoped."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.grounding.grading import grade_mcq, grade_short_answer
from app.models import Attempt, Question, User
from app.repositories import attempts as attempts_repo
from app.repositories import collections as collections_repo
from app.repositories import documents as documents_repo
from app.repositories import topics as topics_repo
from app.schemas.attempt import DailyProgress, InsightsResponse, TopicCoverage, accuracy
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


INSIGHT_DAYS = 14
NEEDS_REVIEW_BELOW = 0.6
MASTERED_ACCURACY = 0.85
MASTERED_MIN_ATTEMPTS = 3


def _coverage_status(attempts: int, acc: float) -> str:
    if attempts == 0:
        return "not_started"
    if acc < NEEDS_REVIEW_BELOW:
        return "needs_review"
    if acc >= MASTERED_ACCURACY and attempts >= MASTERED_MIN_ATTEMPTS:
        return "mastered"
    return "on_track"


def get_document_insights(db: Session, user: User, document_id: uuid.UUID) -> InsightsResponse:
    """Topic coverage and recent activity for one document (all owner-scoped)."""
    document = documents_repo.get_owned(db, user.id, document_id)
    if document is None:
        raise NotFoundError("Document not found.")
    cid = document.collection_id

    names: dict[uuid.UUID, str] = {}
    spans: dict[uuid.UUID, tuple[int, int]] = {}
    for row in topics_repo.document_topics(db, document.id, cid):
        names.setdefault(row.topic_id, row.topic_name)
        low, high = spans.get(row.topic_id, (row.start_page, row.end_page))
        spans[row.topic_id] = (min(low, row.start_page), max(high, row.end_page))

    performance = {
        topic: (name, n, right)
        for topic, name, n, right in attempts_repo.per_topic_totals(db, user.id, cid, document.id)
    }
    counts = attempts_repo.topic_question_counts(db, user.id, cid, document.id)

    keys: list[uuid.UUID | None] = list(names)
    for key in [*performance, *counts]:
        if key not in keys:
            keys.append(key)

    topics: list[TopicCoverage] = []
    covered = 0
    for key in keys:
        _, n, right = performance.get(key, (None, 0, 0))
        total, tried = counts.get(key, (0, 0))
        if key is None:
            name = "Whole document"
        else:
            name = names.get(key) or (performance[key][0] if key in performance else None)
            name = name or "Other topic"
        if key in names and n > 0:
            covered += 1
        acc = accuracy(right, n)
        span = spans.get(key) if key is not None else None
        topics.append(
            TopicCoverage(
                topic_id=key,
                topic_name=name,
                start_page=span[0] if span else None,
                end_page=span[1] if span else None,
                questions_total=total,
                questions_attempted=tried,
                attempts=n,
                correct=right,
                accuracy=acc,
                status=_coverage_status(n, acc),  # type: ignore[arg-type]
            )
        )

    today = datetime.now(UTC).date()
    first = today - timedelta(days=INSIGHT_DAYS - 1)
    buckets = {first + timedelta(days=i): [0, 0] for i in range(INSIGHT_DAYS)}
    since = datetime.combine(first, time.min, tzinfo=UTC)
    for created, ok in attempts_repo.attempt_times(db, user.id, cid, document.id, since):
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        bucket = buckets.get(created.astimezone(UTC).date())
        if bucket is not None:
            bucket[0] += 1
            bucket[1] += 1 if ok else 0

    days = sorted(buckets)
    index = len(days) - 1
    if buckets[days[index]][0] == 0:
        index -= 1  # today has no attempts yet: the streak may still be alive from yesterday
    streak = 0
    while index >= 0 and buckets[days[index]][0] > 0:
        streak += 1
        index -= 1

    return InsightsResponse(
        topics_total=len(names),
        topics_covered=covered,
        current_streak_days=streak,
        topics=topics,
        daily=[
            DailyProgress(date=day.isoformat(), attempts=buckets[day][0], correct=buckets[day][1])
            for day in days
        ],
    )