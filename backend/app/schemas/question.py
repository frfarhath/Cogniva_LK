# backend/app/schemas/question.py
"""Request and response schemas for generated questions.

Question responses never include the answer or the source excerpt, so a quiz taker cannot
read them from a list. The answer endpoint returns both.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import Question

QuestionKind = Literal["mcq", "short_answer", "practice"]


class GenerateQuestionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: QuestionKind = "mcq"
    count: int = Field(default=5, ge=1, le=10)
    topic_id: uuid.UUID | None = Field(
        default=None, description="Only use the pages where this topic appears."
    )
    document_id: uuid.UUID | None = Field(default=None, description="Only use this document.")


class QuestionOrigin(BaseModel):
    document_id: uuid.UUID
    document_filename: str
    page_number: int


class QuestionSource(QuestionOrigin):
    chunk_id: uuid.UUID | None  # None once the document was reprocessed
    excerpt: str


class QuestionResponse(BaseModel):
    id: uuid.UUID
    collection_id: uuid.UUID
    kind: QuestionKind
    question: str
    options: list[str] | None
    topic_id: uuid.UUID | None
    source: QuestionOrigin
    created_at: datetime


class QuestionAnswerResponse(BaseModel):
    id: uuid.UUID
    kind: QuestionKind
    correct_index: int | None
    answer: str
    explanation: str
    source: QuestionSource


class GenerateQuestionsResponse(BaseModel):
    requested: int
    created: int
    skipped_duplicates: int
    rejected: int
    model: str | None
    questions: list[QuestionResponse]


def to_question(question: Question, filename: str) -> QuestionResponse:
    return QuestionResponse(
        id=question.id,
        collection_id=question.collection_id,
        kind=question.kind,  # type: ignore[arg-type]
        question=question.question_text,
        options=question.options,
        topic_id=question.topic_id,
        source=QuestionOrigin(
            document_id=question.document_id,
            document_filename=filename,
            page_number=question.page_number,
        ),
        created_at=question.created_at,
    )


def to_answer(question: Question, filename: str) -> QuestionAnswerResponse:
    return QuestionAnswerResponse(
        id=question.id,
        kind=question.kind,  # type: ignore[arg-type]
        correct_index=question.correct_index,
        answer=question.answer_text,
        explanation=question.explanation,
        source=QuestionSource(
            document_id=question.document_id,
            document_filename=filename,
            page_number=question.page_number,
            chunk_id=question.chunk_id,
            excerpt=question.source_excerpt,
        ),
    )