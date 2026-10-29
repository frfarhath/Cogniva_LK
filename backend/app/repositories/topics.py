# backend/app/repositories/topics.py
"""Persistence for document sections, topics and topic aliases."""

import uuid
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from sqlalchemy import Row, and_, delete, distinct, func, select, update
from sqlalchemy.orm import Session

from app.models import Collection, Document, DocumentSection, Topic, TopicAlias

if TYPE_CHECKING:
    from app.ingestion.structure import DetectedSection


# ---- Sections and refresh support ----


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

    FOR NO KEY UPDATE on PostgreSQL: it serializes topic changes but does not block inserts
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


# ---- Topics and aliases ----


def get_owned(
    db: Session, owner_id: uuid.UUID, topic_id: uuid.UUID, *, fresh: bool = False
) -> Topic | None:
    """An owner-scoped lookup. fresh=True re-reads the row even if it is already loaded."""
    statement = select(Topic).where(Topic.id == topic_id, Topic.owner_id == owner_id)
    if fresh:
        statement = statement.execution_options(populate_existing=True)
    return db.scalar(statement)


def topic_by_normalized_name(
    db: Session, collection_id: uuid.UUID, normalized_name: str
) -> Topic | None:
    return db.scalar(
        select(Topic).where(
            Topic.collection_id == collection_id, Topic.normalized_name == normalized_name
        )
    )


def alias_owner(
    db: Session, collection_id: uuid.UUID, normalized_alias: str
) -> uuid.UUID | None:
    """The topic that owns this alias in the collection, if any."""
    return db.scalar(
        select(TopicAlias.topic_id).where(
            TopicAlias.collection_id == collection_id,
            TopicAlias.normalized_alias == normalized_alias,
        )
    )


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
            normalized_alias=normalized_alias)
    )
    db.flush()


def move_aliases(db: Session, from_topic_id: uuid.UUID, to_topic_id: uuid.UUID) -> None:
    """Point every alias of one topic at another topic of the same collection."""
    db.execute(
        update(TopicAlias).where(TopicAlias.topic_id == from_topic_id).values(topic_id=to_topic_id)
    )


def delete_topics(db: Session, topic_ids: Sequence[uuid.UUID]) -> None:
    """Delete topics; the database cascades to their aliases."""
    if topic_ids:
        db.execute(delete(Topic).where(Topic.id.in_(list(topic_ids))))


# ---- Reads for the API ----


def _counts_statement(*filters: Any):
    """Topics with the number of distinct documents and of sections that belong to them."""
    sections = (
        select(
            DocumentSection.id.label("section_id"),
            DocumentSection.normalized_title.label("normalized_title"),
            Document.id.label("document_id"),
            Document.collection_id.label("collection_id"),
        )
        .join(Document, Document.id == DocumentSection.document_id)
        .subquery()
    )
    return (
        select(
            Topic,
            func.count(distinct(sections.c.document_id)),
            func.count(sections.c.section_id),
        )
        .outerjoin(TopicAlias, TopicAlias.topic_id == Topic.id)
        .outerjoin(
            sections,
            and_(
                sections.c.normalized_title == TopicAlias.normalized_alias,
                sections.c.collection_id == Topic.collection_id,
            ),
        )
        .where(*filters)
        .group_by(Topic.id)
    )


def list_with_counts(
    db: Session, collection_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[tuple[Topic, int, int]], int]:
    statement = (
        _counts_statement(Topic.collection_id == collection_id)
        .order_by(Topic.normalized_name, Topic.id)
        .limit(limit)
        .offset(offset)
    )
    rows = [(topic, int(docs), 
             int(sections)) for topic, docs, 
             sections in db.execute(statement)]
    total = db.scalar(
        select(func.count()).select_from(Topic).where(
            Topic.collection_id == collection_id))
    return rows, int(total or 0)


def get_with_counts(db: Session, topic_id: uuid.UUID) -> tuple[Topic, int, int] | None:
    row = db.execute(_counts_statement(Topic.id == topic_id)).one_or_none()
    if row is None:
        return None
    topic, docs, sections = row
    return topic, int(docs), int(sections)


def _sources_select(topic_id: uuid.UUID, *columns: Any):
    return (
        select(*columns)
        .select_from(DocumentSection)
        .join(Document, Document.id == DocumentSection.document_id)
        .join(
            TopicAlias,
            and_(
                TopicAlias.normalized_alias == DocumentSection.normalized_title,
                TopicAlias.collection_id == Document.collection_id,
            ),
        )
        .where(TopicAlias.topic_id == topic_id)
    )


def list_sources(
    db: Session, topic_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[Row[Any]], int]:
    statement = (
        _sources_select(
            topic_id,
            Document.id.label("document_id"),
            Document.original_filename.label("document_filename"),
            DocumentSection.title.label("section_title"),
            DocumentSection.level.label("level"),
            DocumentSection.start_page.label("start_page"),
            DocumentSection.end_page.label("end_page"),
            DocumentSection.method.label("method"),
        )
        .order_by(Document.original_filename, Document.id, DocumentSection.ordinal)
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.execute(statement).all())
    total = db.scalar(_sources_select(topic_id, func.count(DocumentSection.id)))
    return rows, int(total or 0)


def document_topics(
    db: Session, document_id: uuid.UUID, collection_id: uuid.UUID
) -> list[Row[Any]]:
    """The topics found in one document, in document order, with each section's pages."""
    statement = (
        select(
            Topic.id.label("topic_id"),
            Topic.name.label("topic_name"),
            DocumentSection.title.label("section_title"),
            DocumentSection.level.label("level"),
            DocumentSection.start_page.label("start_page"),
            DocumentSection.end_page.label("end_page"),
        )
        .select_from(DocumentSection)
        .join(
            TopicAlias,
            and_(
                TopicAlias.normalized_alias == DocumentSection.normalized_title,
                TopicAlias.collection_id == collection_id,
            ),
        )
        .join(Topic, Topic.id == TopicAlias.topic_id)
        .where(DocumentSection.document_id == document_id)
        .order_by(DocumentSection.ordinal)
    )
    return list(db.execute(statement).all())