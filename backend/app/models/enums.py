# backend/app/models/enums.py
"""Enumerations shared by models, schemas and services."""

from enum import StrEnum


class DocumentStatus(StrEnum):
    """Processing state of an uploaded document."""

    PENDING = "pending"
    VALIDATING = "validating"
    EXTRACTING = "extracting"
    CHUNKING = "chunking"
    EMBEDDING = "embedding"
    INDEXING = "indexing"
    EXTRACTING_TOPICS = "extracting_topics"
    READY = "ready"
    PARTIALLY_FAILED = "partially_failed"
    FAILED = "failed"