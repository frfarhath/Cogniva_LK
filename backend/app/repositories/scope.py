# backend/app/repositories/scope.py
"""Lookups that narrow work to one document, or place a page inside a topic."""

import uuid
from collections.abc import Collection

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import Chunk, DocumentSection, TopicAlias


def document_chunk_ids(db: Session, document_id: uuid.UUID) -> set[uuid.UUID]:
    """Every chunk id of one document (used to restrict search to that document)."""
    return set(db.scalars(select(Chunk.id).where(Chunk.document_id == document_id)))


def topic_ids_for_pages(
    db: Session, document_id: uuid.UUID, collection_id: uuid.UUID, pages: Collection[int]
) -> dict[int, uuid.UUID]:
    """Map each page to the topic of the section that started most recently on or before it.

    A page can lie inside several nested or neighbouring sections. The one that STARTED last
    wins (a deeper level breaks ties), so a page that holds a new heading belongs to that heading
    and pages inside a sub-section belong to the sub-section. Pages in no section are omitted.
    """
    if not pages:
        return {}
    rows = db.execute(
        select(
            DocumentSection.start_page,
            DocumentSection.end_page,
            DocumentSection.level,
            DocumentSection.ordinal,
            TopicAlias.topic_id,
        )
        .select_from(DocumentSection)
        .join(
            TopicAlias,
            and_(
                TopicAlias.normalized_alias == DocumentSection.normalized_title,
                TopicAlias.collection_id == collection_id,
            ),
        )
        .where(DocumentSection.document_id == document_id)
    ).all()

    found: dict[int, uuid.UUID] = {}
    for page in pages:
        best: tuple[tuple[int, int, int], uuid.UUID] | None = None
        for start, end, level, ordinal, topic_id in rows:
            if start <= page <= end:
                rank = (start, level, ordinal)
                if best is None or rank > best[0]:
                    best = (rank, topic_id)
        if best is not None:
            found[page] = best[1]
    return found
