# backend/app/schemas/search.py
"""Request and response schemas for search, reindex and index status."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    topic_id: uuid.UUID | None = Field(
        default=None, description="Only search the pages where this topic appears."
    )
    min_score: float | None = Field(
        default=None, ge=-1.0, le=1.0, description="Drop hits with a lower cosine similarity."
    )


class SearchResultItem(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_filename: str
    page_number: int
    chunk_index: int
    score: float
    content: str


class SearchResponse(BaseModel):
    query: str
    topic_id: uuid.UUID | None
    results: list[SearchResultItem]


class ReindexResponse(BaseModel):
    model_name: str
    embedded_chunks: int
    indexed_chunks: int


class IndexStatusResponse(BaseModel):
    configured: bool
    model_name: str | None
    total_chunks: int
    embedded_chunks: int
    indexed_chunks: int
    built_at: datetime | None
    up_to_date: bool