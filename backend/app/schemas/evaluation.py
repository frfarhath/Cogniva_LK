# backend/app/schemas/evaluation.py
import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class RelevantPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: uuid.UUID
    page_number: int = Field(ge=1)


class EvalCaseRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(min_length=1, max_length=1000)
    relevant: list[RelevantPage] = Field(min_length=1, max_length=50)
    topic_id: uuid.UUID | None = None


class RetrievalEvalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cases: list[EvalCaseRequest] = Field(min_length=1, max_length=50)
    ks: list[Annotated[int, Field(ge=1, le=20)]] = Field(
        default_factory=lambda: [1, 3, 5], min_length=1, max_length=5
    )


class CaseMetrics(BaseModel):
    query: str
    retrieved: list[RelevantPage]
    metrics: dict[str, float]


class RetrievalEvalResponse(BaseModel):
    ks: list[int]
    cases: list[CaseMetrics]
    aggregate: dict[str, float]