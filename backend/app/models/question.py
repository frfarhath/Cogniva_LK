# backend/app/models/question.py
"""Generated practice questions with their source provenance.

document_id/page_number/source_excerpt always identify where the question came from. chunk_id is
a convenience link: when a document is reprocessed its chunks are replaced and chunk_id becomes
NULL, while the page and the excerpt snapshot remain.
"""

import uuid

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Question(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (
        # Composite FK: a question's owner must equal its collection's owner.
        ForeignKeyConstraint(
            ["collection_id", "owner_id"],
            ["collections.id", "collections.owner_id"],
            ondelete="CASCADE",
            name="fk_questions_collection_owner",
        ),
        UniqueConstraint("collection_id", 
                         "fingerprint", 
                         name="uq_questions_collection_fingerprint"),
        CheckConstraint("kind IN ('mcq', 'short_answer')", name="kind_valid"),
        CheckConstraint("page_number >= 1", name="page_number_positive"),
        CheckConstraint(
            "kind <> 'mcq' OR (correct_index IS NOT NULL AND correct_index BETWEEN 0 AND 3)",
            name="mcq_correct_index_valid",
        ),
        Index("ix_questions_collection_id_kind", "collection_id", "kind"),
        Index("ix_questions_owner_id", "owner_id"),
        Index("ix_questions_document_id", "document_id"),
        Index("ix_questions_chunk_id", "chunk_id"),
    )

    collection_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("chunks.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based

    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # "mcq" or "short_answer"
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)  # MCQ only
    correct_index: Mapped[int | None] = mapped_column(Integer, nullable=True)  # MCQ only
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    source_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)