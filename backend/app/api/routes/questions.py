# backend/app/api/routes/questions.py
"""Question endpoints. Route handlers stay thin; rules live in the service layer."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.api.dependencies import CurrentUser, DbSession, LLMDep, PaginationDep, SettingsDep
from app.schemas.common import Page
from app.schemas.question import (
    GenerateQuestionsRequest,
    GenerateQuestionsResponse,
    QuestionAnswerResponse,
    QuestionKind,
    QuestionResponse,
    to_answer,
    to_question,
)
from app.schemas.study import DocumentQuestionsRequest
from app.services import questions as questions_service

router = APIRouter(tags=["questions"])

_GENERATE_ERRORS = {
    404: {"description": "Collection, topic or document not found"},
    409: {"description": "No processed text to write questions from"},
    429: {"description": "The language model is rate limited"},
    503: {"description": "Generation is not configured, or the model is unavailable"},
    504: {"description": "The language model timed out"},
}


def _generation_response(
    requested: int, response: Response, result: questions_service.GenerationResult
) -> GenerateQuestionsResponse:
    if not result.created:
        response.status_code = 200
    return GenerateQuestionsResponse(
        requested=requested,
        created=len(result.created),
        skipped_duplicates=result.skipped_duplicates,
        rejected=result.rejected,
        model=result.model,
        questions=[to_question(question, name) for question, name in result.created],
    )


@router.post(
    "/collections/{collection_id}/questions/generate",
    response_model=GenerateQuestionsResponse,
    status_code=201,
    summary="Generate practice questions from the collection's documents",
    description=(
        "Returns 201 when at least one question was stored, otherwise 200 (for example when "
        "all generated questions were duplicates or failed validation). Questions never "
        "include answers; use `GET /questions/{id}/answer`. Near-duplicates of earlier "
        "questions are skipped, and each question is linked to the topic of its page."
    ),
    responses=_GENERATE_ERRORS,
)
def generate_questions(
    collection_id: uuid.UUID,
    payload: GenerateQuestionsRequest,
    response: Response,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    llm: LLMDep,
    settings: SettingsDep,
) -> GenerateQuestionsResponse:
    request.app.state.llm_rate_limiter.check(
        str(user.id),
        settings.llm_rate_limit_per_minute,
    )

    result = questions_service.generate_questions(
        db,
        user,
        collection_id,
        kind=payload.kind,
        count=payload.count,
        topic_id=payload.topic_id,
        document_id=payload.document_id,
        llm=llm,
        settings=settings,
    )
    return _generation_response(payload.count, response, result)


@router.post(
    "/documents/{document_id}/questions/generate",
    response_model=GenerateQuestionsResponse,
    status_code=201,
    summary="Generate practice questions (MCQ or short answer) from ONE document",
    responses=_GENERATE_ERRORS,
)
def generate_document_questions(
    document_id: uuid.UUID,
    payload: DocumentQuestionsRequest,
    response: Response,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    llm: LLMDep,
    settings: SettingsDep,
) -> GenerateQuestionsResponse:
    request.app.state.llm_rate_limiter.check(
        str(user.id),
        settings.llm_rate_limit_per_minute,
    )
    result = questions_service.generate_for_document(
        db,
        user,
        document_id,
        kind=payload.kind,
        count=payload.count,
        topic_id=payload.topic_id,
        llm=llm,
        settings=settings,
    )
    return _generation_response(payload.count, response, result)


@router.delete(
    "/documents/{document_id}/questions",
    status_code=204,
    summary="Delete the questions generated from one document (and their attempts)",
)
def reset_document_questions(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    questions_service.reset_document_questions(db, user, document_id)
    return Response(status_code=204)


@router.get(
    "/collections/{collection_id}/questions",
    response_model=Page[QuestionResponse],
    summary="List a collection's questions (without answers)",
)
def list_questions(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    pagination: PaginationDep,
    kind: Annotated[QuestionKind | None, Query(description="Only this kind.")] = None,
    document_id: Annotated[uuid.UUID | None, Query(description="Only this document.")] = None,
    topic_id: Annotated[uuid.UUID | None, Query(description="Only this topic.")] = None,
) -> Page[QuestionResponse]:
    rows, total = questions_service.list_questions(
        db,
        user,
        collection_id,
        kind=kind,
        document_id=document_id,
        topic_id=topic_id,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return Page[QuestionResponse](
        items=[to_question(question, name) for question, name in rows],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get("/questions/{question_id}", response_model=QuestionResponse, summary="Get a question")
def get_question(question_id: uuid.UUID, user: CurrentUser, db: DbSession) -> QuestionResponse:
    return to_question(*questions_service.get_question(db, user, question_id))


@router.get(
    "/questions/{question_id}/answer",
    response_model=QuestionAnswerResponse,
    summary="The answer, explanation and source excerpt of a question",
)
def get_question_answer(
    question_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> QuestionAnswerResponse:
    return to_answer(*questions_service.get_question(db, user, question_id))


@router.delete("/questions/{question_id}", status_code=204, summary="Delete a question")
def delete_question(question_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    questions_service.delete_question(db, user, question_id)
    return Response(status_code=204)
