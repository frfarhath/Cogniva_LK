# backend/app/schemas/chat.py
"""Request and response schemas for document chat."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import ChatMessage


class ChatAskRequest(BaseModel):
    """A question about one document. Also used to edit an earlier question."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    question: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)
    topic_id: uuid.UUID | None = Field(
        default=None, description="Only use the pages where this topic appears."
    )


class ChatSource(BaseModel):
    source_id: str
    chunk_id: uuid.UUID | None = None
    document_id: uuid.UUID
    document_filename: str
    page_number: int
    score: float | None = None
    content: str


class ChatVerification(BaseModel):
    citations_valid: bool
    faithful: bool
    supported_ratio: float


class ChatMessageResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    status: Literal["answered", "unverified", "insufficient_evidence"] | None
    note: str | None
    top_score: float | None
    topic_id: uuid.UUID | None
    model: str | None
    sources: list[ChatSource]
    verification: ChatVerification | None
    created_at: datetime


class ChatExchangeResponse(BaseModel):
    """One question and its answer, as stored."""

    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse

class PracticeAskRequest(BaseModel):
    """Put one generated practice question (and its stored answer) into a document's chat."""

    model_config = ConfigDict(extra="forbid")

    question_id: uuid.UUID


def to_chat_message(message: ChatMessage) -> ChatMessageResponse:
    return ChatMessageResponse(
        id=message.id,
        document_id=message.document_id,
        role=message.role,  # type: ignore[arg-type]
        content=message.content,
        status=message.status,  # type: ignore[arg-type]
        note=message.note,
        top_score=message.top_score,
        topic_id=message.topic_id,
        model=message.model_name,
        sources=[ChatSource(**source) for source in (message.sources or [])],
        verification=ChatVerification(**message.verification) if message.verification else None,
        created_at=message.created_at,
    )


