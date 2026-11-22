
# backend/app/api/routes/attempts.py
"""Quiz attempt endpoints. Route handlers stay thin; rules live in the service layer."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.dependencies import CurrentUser, DbSession, PaginationDep
from app.schemas.attempt import (
    AttemptRequest,
    AttemptResponse,
    AttemptSummary,
    InsightsResponse,
    ProgressResponse,
    TopicProgress,
    accuracy,
    to_attempt_response,
    to_attempt_summary,
)
from app.schemas.common import Page
from app.services import attempts as attempts_service

router = APIRouter(tags=["attempts"])


def _to_response(progress: attempts_service.Progress) -> ProgressResponse:
    """Convert service-layer progress into its API response schema."""
    return ProgressResponse(
        attempts=progress.attempts,
        correct=progress.correct,
        accuracy=accuracy(progress.correct, progress.attempts),
        questions_attempted=progress.questions_attempted,
        questions_total=progress.questions_total,
        topics=[
            TopicProgress(
                topic_id=row.topic_id,
                topic_name=row.topic_name,
                attempts=row.attempts,
                correct=row.correct,
                accuracy=accuracy(row.correct, row.attempts),
            )
            for row in progress.topics
        ],
    )


@router.post(
    "/questions/{question_id}/attempts",
    response_model=AttemptResponse,
    status_code=201,
    summary="Answer a question: returns the grade, the correct answer and the explanation",
    description=(
        "Multiple choice: send `selected_index`. Short answer: send `response_text`; it is "
        "graded by word overlap with the expected answer, so show the expected answer too."
    ),
    responses={
        404: {"description": "Question not found"},
        422: {"description": "The response does not fit the question's kind"},
    },
)
def submit_attempt(
    question_id: uuid.UUID,
    payload: AttemptRequest,
    user: CurrentUser,
    db: DbSession,
) -> AttemptResponse:
    attempt, question, filename = attempts_service.submit_attempt(
        db,
        user,
        question_id,
        selected_index=payload.selected_index,
        response_text=payload.response_text,
    )
    return to_attempt_response(attempt, question, filename)


@router.get(
    "/collections/{collection_id}/attempts",
    response_model=Page[AttemptSummary],
    summary="List your attempts in a collection, newest first",
)
def list_attempts(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    pagination: PaginationDep,
    question_id: Annotated[
        uuid.UUID | None,
        Query(description="Only this question."),
    ] = None,
) -> Page[AttemptSummary]:
    items, total = attempts_service.list_attempts(
        db,
        user,
        collection_id,
        question_id=question_id,
        limit=pagination.limit,
        offset=pagination.offset,
    )

    return Page[AttemptSummary](
        items=[to_attempt_summary(item) for item in items],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get(
    "/collections/{collection_id}/progress",
    response_model=ProgressResponse,
    summary="Accuracy overall and per topic",
)
def get_progress(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> ProgressResponse:
    progress = attempts_service.get_progress(db, user, collection_id)
    return _to_response(progress)


@router.get(
    "/documents/{document_id}/progress",
    response_model=ProgressResponse,
    summary="Accuracy overall and per topic for ONE document",
)
def get_document_progress(
    document_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> ProgressResponse:
    progress = attempts_service.get_document_progress(
        db,
        user,
        document_id,
    )
    return _to_response(progress)


@router.delete(
    "/collections/{collection_id}/attempts",
    status_code=204,
    summary="Reset your progress in a collection (questions are kept)",
)
def reset_progress(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> Response:
    attempts_service.reset_progress(db, user, collection_id)
    return Response(status_code=204)

@router.get(
    "/documents/{document_id}/insights",
    response_model=InsightsResponse,
    summary="Topic coverage and the last 14 days of quiz activity for ONE document",
)
def get_document_insights(
    document_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> InsightsResponse:
    return attempts_service.get_document_insights(db, user, document_id)