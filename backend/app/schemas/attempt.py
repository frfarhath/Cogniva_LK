
"""Request and response schemas for quiz attempts and progress."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import Attempt, Question
from app.schemas.question import QuestionKind, QuestionSource, to_answer


class AttemptRequest(BaseModel):
    """Multiple choice: send selected_index (0-3). Short answer: send response_text."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    selected_index: int | None = Field(default=None, ge=0, le=3)
    response_text: str | None = Field(default=None, max_length=2000)


class AttemptSummary(BaseModel):
    id: uuid.UUID
    question_id: uuid.UUID
    is_correct: bool
    score: float
    selected_index: int | None
    response_text: str | None
    created_at: datetime


class AttemptResponse(AttemptSummary):
    """The grade plus the revealed answer, so the UI can show feedback immediately."""

    kind: QuestionKind
    correct_index: int | None
    correct_answer: str
    explanation: str
    source: QuestionSource


class TopicProgress(BaseModel):
    topic_id: uuid.UUID | None  # None groups questions generated without a topic filter
    topic_name: str | None
    attempts: int
    correct: int
    accuracy: float


class ProgressResponse(BaseModel):
    attempts: int
    correct: int
    accuracy: float
    questions_attempted: int
    questions_total: int
    topics: list[TopicProgress]


CoverageStatus = Literal["not_started", "needs_review", "on_track", "mastered"]


class TopicCoverage(BaseModel):
    topic_id: uuid.UUID | None  # None = questions generated for the whole document
    topic_name: str
    start_page: int | None
    end_page: int | None
    questions_total: int
    questions_attempted: int
    attempts: int
    correct: int
    accuracy: float
    status: CoverageStatus


class DailyProgress(BaseModel):
    date: str  # YYYY-MM-DD (UTC)
    attempts: int
    correct: int


class InsightsResponse(BaseModel):
    topics_total: int
    topics_covered: int
    current_streak_days: int
    topics: list[TopicCoverage]
    daily: list[DailyProgress]


def accuracy(correct: int, attempts: int) -> float:
    return round(correct / attempts, 3) if attempts else 0.0


def to_attempt_summary(attempt: Attempt) -> AttemptSummary:
    return AttemptSummary(
        id=attempt.id,
        question_id=attempt.question_id,
        is_correct=attempt.is_correct,
        score=attempt.score,
        selected_index=attempt.selected_index,
        response_text=attempt.response_text,
        created_at=attempt.created_at,
    )


def to_attempt_response(attempt: Attempt, question: Question, filename: str) -> AttemptResponse:
    answer = to_answer(question, filename)
    return AttemptResponse(
        **to_attempt_summary(attempt).model_dump(),
        kind=answer.kind,
        correct_index=answer.correct_index,
        correct_answer=answer.answer,
        explanation=answer.explanation,
        source=answer.source,
    )
