# backend/app/schemas/study.py
"""Schemas for the study dashboard and the document-level question shortcuts."""

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models import DocumentStatus
from app.schemas.question import QuestionKind


class DocumentQuestionsRequest(BaseModel):
    """Generate practice questions from one document (the document comes from the URL)."""

    model_config = ConfigDict(extra="forbid")

    kind: QuestionKind = "mcq"
    count: int = Field(default=5, ge=1, le=10)
    topic_id: uuid.UUID | None = Field(
        default=None, description="Only use the pages where this topic appears."
    )


class DocumentStats(BaseModel):
    document_id: uuid.UUID
    filename: str
    status: DocumentStatus
    page_count: int | None
    chunk_count: int
    messages: int  # questions asked in chat
    questions_total: int
    mcq_questions: int
    short_answer_questions: int
    attempts: int
    correct: int
    accuracy: float
    questions_attempted: int


class CollectionStats(BaseModel):
    collection_id: uuid.UUID
    documents: int
    ready_documents: int
    topics: int
    messages: int
    questions_total: int
    attempts: int
    correct: int
    accuracy: float
    questions_attempted: int
    per_document: list[DocumentStats]
