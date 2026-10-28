# backend/app/repositories/topics.py
"""Persistence for document sections, topics and topic aliases."""

import uuid
from collections.abc import Sequence
from typing import TYPE_CHECKING

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Collection, Document, DocumentSection, Topic, TopicAlias

if TYPE_CHECKING:
    from app.ingestion.structure import DetectedSection


def replace_sections(
    db: Session, document_id: uuid.UUID, sections: Sequence["DetectedSection"]
) -> None:
    """Replace a document's sections (the caller commits)."""
    db.execute(delete(DocumentSection).where(DocumentSection.document_id == document_id))
    db.add_all(
        DocumentSection(
            document_id=document_id,
            ordinal=section.ordinal,
            title=section.title,
            normalized_title=section.normalized_title,
            level=section.level,
            start_page=section.start_page,
            end_page=section.end_page,
            method=section.method,
        )
        for section in sections
    )
    db.flush()


def lock_collection_owner(db: Session, collection_id: uuid.UUID) -> uuid.UUID | None:
    """Lock the collection row for the rest of the transaction and return its owner.

    FOR NO KEY UPDATE on PostgreSQL: it serializes topic refreshes but does not block inserts
    of documents (which only take a key-share lock). SQLite ignores the lock. None means the
    collection does not exist.
    """
    return db.scalar(
        select(Collection.owner_id)
        .where(Collection.id == collection_id)
        .with_for_update(key_share=True)
    )


def section_titles(db: Session, collection_id: uuid.UUID) -> list[tuple[str, str]]:
    """(normalized_title, title) of every section of every document in the collection."""
    statement = (
        select(DocumentSection.normalized_title, DocumentSection.title)
        .join(Document, Document.id == DocumentSection.document_id)
        .where(Document.collection_id == collection_id)
    )
    return [(normalized, title) for normalized, title in db.execute(statement)]


def alias_map(db: Session, collection_id: uuid.UUID) -> dict[str, uuid.UUID]:
    statement = select(TopicAlias.normalized_alias, TopicAlias.topic_id).where(
        TopicAlias.collection_id == collection_id
    )
    return {alias: topic_id for alias, topic_id in db.execute(statement)}


def topics_by_normalized_name(db: Session, collection_id: uuid.UUID) -> dict[str, Topic]:
    topics = db.scalars(select(Topic).where(Topic.collection_id == collection_id))
    return {topic.normalized_name: topic for topic in topics}


def add_topic(
    db: Session, collection_id: uuid.UUID, owner_id: uuid.UUID, name: str, normalized_name: str
) -> Topic:
    """Insert and flush (the caller commits)."""
    topic = Topic(
        collection_id=collection_id,
        owner_id=owner_id,
        name=name,
        normalized_name=normalized_name,
    )
    db.add(topic)
    db.flush()
    return topic


def add_alias(
    db: Session, topic_id: uuid.UUID, collection_id: uuid.UUID, normalized_alias: str
) -> None:
    db.add(
             TopicAlias(
                topic_id=topic_id,
                collection_id=collection_id,
                normalized_alias=normalized_alias,
            )
    ) 
    db.flush()


def delete_topics(db: Session, topic_ids: Sequence[uuid.UUID]) -> None:
    """Delete topics; the database cascades to their aliases."""
    if topic_ids:
        db.execute(delete(Topic).where(Topic.id.in_(list(topic_ids))))