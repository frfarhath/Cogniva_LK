# backend/app/models/topic.py
"""Document sections (detected structure) and collection topics derived from them.

How the pieces fit:
  * DocumentSection: a heading found in one PDF, with its page range. Replaced as a whole when
    the document is reprocessed.
  * Topic: a named subject inside one collection.
  * TopicAlias: a normalized section title that belongs to a topic. A section belongs to a topic
    when its normalized_title equals one of the topic's aliases (same collection). There is no
    separate section-to-topic link table, so membership can never drift out of sync.
"""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class DocumentSection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A heading detected in one document. Pages are 1-based and the range is inclusive."""

    __tablename__ = "document_sections"
    __table_args__ = (
        UniqueConstraint("document_id", "ordinal", name="uq_document_sections_document_ordinal"),
        CheckConstraint("ordinal >= 0", name="ordinal_non_negative"),
        CheckConstraint("level >= 1", name="level_positive"),
        CheckConstraint("start_page >= 1 AND end_page >= start_page", name="page_range_valid"),
        CheckConstraint("method IN ('outline', 'heading', 'toc')", name="method_valid"),
        Index("ix_document_sections_normalized_title", "normalized_title"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)  # 0-based, document order
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(200), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 = top level
    start_page: Mapped[int] = mapped_column(Integer, nullable=False)
    end_page: Mapped[int] = mapped_column(Integer, nullable=False)
    method: Mapped[str] = mapped_column(String(16), nullable=False)  # "outline" or "heading"


class Topic(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "topics"
    __table_args__ = (
        # Composite FK: a topic's owner must equal its collection's owner.
        ForeignKeyConstraint(
            ["collection_id", "owner_id"],
            ["collections.id", "collections.owner_id"],
            ondelete="CASCADE",
            name="fk_topics_collection_owner",
        ),
        UniqueConstraint(
            "collection_id",
            "normalized_name",
            name="uq_topics_collection_normalized_name",
        ),
        # Target of topic_aliases' composite FK; guarantees alias.collection == topic.collection.
        UniqueConstraint("id", "collection_id", name="uq_topics_id_collection_id"),
        Index("ix_topics_owner_id", "owner_id"),
    )

    collection_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    # True once a person renamed the topic. Refresh then never deletes it automatically.
    is_user_edited: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )


class TopicAlias(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "topic_aliases"
    __table_args__ = (
        ForeignKeyConstraint(
            ["topic_id", "collection_id"],
            ["topics.id", "topics.collection_id"],
            ondelete="CASCADE",
            name="fk_topic_aliases_topic_collection",
        ),
        # One alias belongs to exactly one topic per collection.
        UniqueConstraint(
             "collection_id",
             "normalized_alias",
             name="uq_topic_aliases_collection_alias",
        ),
        Index("ix_topic_aliases_topic_id", "topic_id"),
    )

    topic_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    collection_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    normalized_alias: Mapped[str] = mapped_column(String(200), nullable=False)