# backend/app/api/routes/chat.py
"""Document chat endpoints. Route handlers stay thin; rules live in the service layer."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.api.dependencies import (
    CurrentUser,
    DbSession,
    EmbedderDep,
    IndexStoreDep,
    LLMDep,
    SettingsDep,
)
from app.schemas.chat import (
    ChatAskRequest,
    ChatExchangeResponse,
    ChatMessageResponse,
    PracticeAskRequest,
    to_chat_message,
)
from app.schemas.common import Page
from app.services import chat as chat_service

router = APIRouter(tags=["chat"])

_ASK_ERRORS = {
    404: {"description": "Document, topic or message not found"},
    409: {"description": "The document is not ready, or the index needs rebuilding"},
    429: {"description": "The language model is rate limited"},
    503: {"description": "Answering or search is not configured, or the model is unavailable"},
    504: {"description": "The language model timed out"},
}


def _exchange(pair) -> ChatExchangeResponse:
    asked, answered = pair
    return ChatExchangeResponse(
        user_message=to_chat_message(asked), assistant_message=to_chat_message(answered)
    )


@router.post(
    "/documents/{document_id}/chat/ask",
    response_model=ChatExchangeResponse,
    status_code=201,
    summary="Ask a question about ONE document; the exchange is saved in its chat",
    responses=_ASK_ERRORS,
)
def ask_document(
    document_id: uuid.UUID,
    payload: ChatAskRequest,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    embedder: EmbedderDep,
    index_store: IndexStoreDep,
    llm: LLMDep,
    settings: SettingsDep,
) -> ChatExchangeResponse:
    request.app.state.llm_rate_limiter.check(str(user.id), settings.llm_rate_limit_per_minute)
    return _exchange(
        chat_service.ask(
            db, user, document_id,
            question=payload.question, top_k=payload.top_k, topic_id=payload.topic_id,
            embedder=embedder, index_store=index_store, llm=llm, settings=settings,
        )
    )


@router.get(
    "/documents/{document_id}/chat/history",
    response_model=Page[ChatMessageResponse],
    summary="The saved conversation about a document, oldest first",
)
def chat_history(
    document_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=500, description="Messages per page.")] = 200,
    offset: Annotated[int, Query(ge=0, le=1_000_000, description="Messages to skip.")] = 0,
) -> Page[ChatMessageResponse]:
    items, total = chat_service.list_history(db, user, document_id, limit=limit, offset=offset)
    return Page[ChatMessageResponse](
        items=[to_chat_message(item) for item in items], total=total, limit=limit, offset=offset
    )


@router.delete(
    "/documents/{document_id}/chat/messages",
    status_code=204,
    summary="Clear the conversation about a document",
)
def clear_chat(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    chat_service.clear_history(db, user, document_id)
    return Response(status_code=204)


@router.put(
    "/documents/{document_id}/chat/messages/{message_id}",
    response_model=ChatExchangeResponse,
    summary="Edit one of your questions: it and everything after it is replaced",
    responses={**_ASK_ERRORS, 400: {"description": "Only your own questions can be edited"}},
)
def edit_chat_message(
    document_id: uuid.UUID,
    message_id: uuid.UUID,
    payload: ChatAskRequest,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    embedder: EmbedderDep,
    index_store: IndexStoreDep,
    llm: LLMDep,
    settings: SettingsDep,
) -> ChatExchangeResponse:
    request.app.state.llm_rate_limiter.check(str(user.id), settings.llm_rate_limit_per_minute)
    return _exchange(
        chat_service.edit_message(
            db, user, document_id, message_id,
            question=payload.question, top_k=payload.top_k, topic_id=payload.topic_id,
            embedder=embedder, index_store=index_store, llm=llm, settings=settings,
        )
    )


@router.post(
    "/documents/{document_id}/chat/practice",
    response_model=ChatExchangeResponse,
    status_code=201,
    summary="Add a practice question and its cited answer to the document's chat",
    responses={404: {"description": "Document or question not found"}},
)
def ask_practice_question(
    document_id: uuid.UUID, payload: PracticeAskRequest, user: CurrentUser, db: DbSession
) -> ChatExchangeResponse:
    return _exchange(chat_service.ask_practice(db, user, document_id, payload.question_id))