# backend/app/schemas/document.py
"""Request and response schemas for documents, plus builders from ORM objects."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.ingestion.pipeline import TERMINAL_STATUSES
from app.models import Chunk, Document, DocumentStatus


class DocumentError(BaseModel):
    stage: str | None
    code: str
    message: str | None


class DocumentSummary(BaseModel):
    id: uuid.UUID
    collection_id: uuid.UUID
    original_filename: str
    size_bytes: int
    page_count: int | None
    status: DocumentStatus
    error: DocumentError | None
    created_at: datetime
    processed_at: datetime | None


class DocumentDetail(DocumentSummary):
    sha256: str
    chunk_count: int
    processing_attempts: int
    updated_at: datetime


class DocumentStatusResponse(BaseModel):
    id: uuid.UUID
    status: DocumentStatus
    is_terminal: bool
    error: DocumentError | None
    page_count: int | None
    chunk_count: int
    processing_attempts: int
    processed_at: datetime | None
    updated_at: datetime


class UploadResult(BaseModel):
    filename: str
    outcome: Literal["accepted", "duplicate", "rejected"]
    document_id: uuid.UUID | None = None
    error_code: str | None = None
    message: str | None = None


class UploadResponse(BaseModel):
    accepted: int
    duplicates: int
    rejected: int
    results: list[UploadResult]


class ChunkResponse(BaseModel):
    chunk_index: int
    page_number: int
    char_count: int
    content: str


def _error_of(document: Document) -> DocumentError | None:
    if document.error_code is None:
        return None
    return DocumentError(
        stage=document.error_stage, code=document.error_code, message=document.error_message
    )


def to_summary(document: Document) -> DocumentSummary:
    return DocumentSummary(
        id=document.id,
        collection_id=document.collection_id,
        original_filename=document.original_filename,
        size_bytes=document.size_bytes,
        page_count=document.page_count,
        status=document.status,
        error=_error_of(document),
        created_at=document.created_at,
        processed_at=document.processed_at,
    )


def to_detail(document: Document, chunk_count: int) -> DocumentDetail:
    return DocumentDetail(
        **to_summary(document).model_dump(),
        sha256=document.sha256,
        chunk_count=chunk_count,
        processing_attempts=document.processing_attempts,
        updated_at=document.updated_at,
    )


def to_status(document: Document, chunk_count: int) -> DocumentStatusResponse:
    return DocumentStatusResponse(
        id=document.id,
        status=document.status,
        is_terminal=document.status in TERMINAL_STATUSES,
        error=_error_of(document),
        page_count=document.page_count,
        chunk_count=chunk_count,
        processing_attempts=document.processing_attempts,
        processed_at=document.processed_at,
        updated_at=document.updated_at,
    )


def to_chunk(chunk: Chunk) -> ChunkResponse:
    return ChunkResponse(
        chunk_index=chunk.chunk_index,
        page_number=chunk.page_number,
        char_count=chunk.char_count,
        content=chunk.content,
    )