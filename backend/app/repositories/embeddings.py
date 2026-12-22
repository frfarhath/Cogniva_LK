# backend/app/repositories/embeddings.py
"""Persistence for chunk embeddings and the reads that retrieval needs."""

import uuid
from collections.abc import Sequence
from typing import Any

import numpy as np
from sqlalchemy import Row, and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.embeddings.vectors import bytes_to_matrix, vector_to_bytes
from app.models import Chunk, ChunkEmbedding, Document, DocumentSection, TopicAlias
from app.models.enums import TERMINAL_STATUSES


def chunks_of_document(db: Session, document_id: uuid.UUID) -> list[tuple[uuid.UUID, str]]:
    rows = db.execute(
        select(Chunk.id, Chunk.content)
        .where(Chunk.document_id == document_id)
        .order_by(Chunk.chunk_index)
    )
    return [(chunk_id, content) for chunk_id, content in rows]


def replace_embeddings(
    db: Session, chunk_ids: Sequence[uuid.UUID], vectors: np.ndarray, *, model_name: str
) -> None:
    """Store one vector per chunk, replacing any older one. Flushes; the caller commits."""
    if vectors.ndim != 2 or vectors.shape[0] != len(chunk_ids):
        raise ValueError("There must be exactly one vector row per chunk id.")
    if not chunk_ids:
        return
    db.execute(delete(ChunkEmbedding).where(ChunkEmbedding.chunk_id.in_(list(chunk_ids))))
    dimension = int(vectors.shape[1])
    db.add_all(
        ChunkEmbedding(
            chunk_id=chunk_id,
            model_name=model_name,
            dimension=dimension,
            vector=vector_to_bytes(vectors[row]),
        )
        for row, chunk_id in enumerate(chunk_ids)
    )
    db.flush()


def chunks_needing_embedding(
    db: Session, collection_id: uuid.UUID, model_name: str, dimension: int, *, limit: int
) -> list[tuple[uuid.UUID, str]]:
    """Chunks of finished documents with no vector from this model (used by reindex)."""
    statement = (
        select(Chunk.id, Chunk.content)
        .join(Document, Document.id == Chunk.document_id)
        .outerjoin(ChunkEmbedding, ChunkEmbedding.chunk_id == Chunk.id)
        .where(
            Document.collection_id == collection_id,
            Document.status.in_(TERMINAL_STATUSES),
            or_(
                ChunkEmbedding.chunk_id.is_(None),
                ChunkEmbedding.model_name != model_name,
                ChunkEmbedding.dimension != dimension,
            ),
        )
        .order_by(Document.created_at, Document.id, Chunk.chunk_index)
        .limit(limit)
    )
    return [(chunk_id, content) for chunk_id, content in db.execute(statement)]


def index_vectors(
    db: Session, collection_id: uuid.UUID, model_name: str, dimension: int
) -> tuple[list[uuid.UUID], np.ndarray]:
    """Every stored vector of this model in the collection, in a stable order."""
    statement = (
        select(ChunkEmbedding.chunk_id, ChunkEmbedding.vector)
        .join(Chunk, Chunk.id == ChunkEmbedding.chunk_id)
        .join(Document, Document.id == Chunk.document_id)
        .where(
            Document.collection_id == collection_id,
            ChunkEmbedding.model_name == model_name,
            ChunkEmbedding.dimension == dimension,
        )
        .order_by(Document.created_at, Document.id, Chunk.chunk_index)
    )
    rows = db.execute(statement).all()
    ids = [chunk_id for chunk_id, _ in rows]
    return ids, bytes_to_matrix([bytes(blob) for _, blob in rows], dimension)


def chunk_total(db: Session, collection_id: uuid.UUID) -> int:
    count = db.scalar(
        select(func.count())
        .select_from(Chunk)
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.collection_id == collection_id)
    )
    return int(count or 0)


def embedded_total(db: Session, collection_id: uuid.UUID, model_name: str) -> int:
    count = db.scalar(
        select(func.count())
        .select_from(ChunkEmbedding)
        .join(Chunk, Chunk.id == ChunkEmbedding.chunk_id)
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.collection_id == collection_id, ChunkEmbedding.model_name == model_name)
    )
    return int(count or 0)


def topic_chunk_ids(db: Session, topic_id: uuid.UUID) -> set[uuid.UUID]:
    """Chunks lying on the pages of any section that belongs to the topic."""
    statement = (
        select(Chunk.id)
        .join(Document, Document.id == Chunk.document_id)
        .join(
            DocumentSection,
            and_(
                DocumentSection.document_id == Chunk.document_id,
                Chunk.page_number >= DocumentSection.start_page,
                Chunk.page_number <= DocumentSection.end_page,
            ),
        )
        .join(
            TopicAlias,
            and_(
                TopicAlias.normalized_alias == DocumentSection.normalized_title,
                TopicAlias.collection_id == Document.collection_id,
            ),
        )
        .where(TopicAlias.topic_id == topic_id)
        .distinct()
    )
    return set(db.scalars(statement))


def chunk_details(
    db: Session, collection_id: uuid.UUID, chunk_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Row[Any]]:
    """Citation data for search hits. Chunks outside the collection are never returned."""
    if not chunk_ids:
        return {}
    statement = (
        select(
            Chunk.id.label("chunk_id"),
            Chunk.document_id.label("document_id"),
            Document.original_filename.label("document_filename"),
            Chunk.page_number.label("page_number"),
            Chunk.chunk_index.label("chunk_index"),
            Chunk.content.label("content"),
        )
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.id.in_(list(chunk_ids)), Document.collection_id == collection_id)
    )
    return {row.chunk_id: row for row in db.execute(statement)}


def chunk_texts(db: Session, collection_id: uuid.UUID) -> tuple[list[uuid.UUID], list[str]]:
    """Every chunk of the collection, for building the keyword index."""
    rows = db.execute(
        select(Chunk.id, Chunk.content)
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.collection_id == collection_id)
        .order_by(Document.created_at, Document.id, Chunk.chunk_index)
    ).all()
    return [row[0] for row in rows], [row[1] for row in rows]