# backend/app/schemas/answer.py
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AnswerRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    question: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)
    topic_id: uuid.UUID | None = None
    document_id: uuid.UUID | None = None  # only answer from this document


class AnswerSource(BaseModel):
    source_id: str
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_filename: str
    page_number: int
    score: float
    content: str


class EvidenceInfo(BaseModel):
    sufficient: bool
    top_score: float | None
    usable_hits: int
    reason: str | None


class UnsupportedSentence(BaseModel):
    sentence: str
    support: float


class VerificationInfo(BaseModel):
    citations_valid: bool
    cited_source_ids: list[str]
    invalid_citations: list[str]
    uncited_sentences: list[str]
    quotes_not_found: list[str]
    faithful: bool
    supported_ratio: float
    unsupported_sentences: list[UnsupportedSentence]


class AnswerResponse(BaseModel):
    status: Literal["answered", "insufficient_evidence", "unverified"]
    answer: str | None
    message: str | None
    model: str | None
    sources: list[AnswerSource]
    evidence: EvidenceInfo
    verification: VerificationInfo | None