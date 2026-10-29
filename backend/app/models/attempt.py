# backend/app/models/attempt.py
"""A learner's answer to one generated question, with its grade.

Attempts are append-only history: answering the same question twice stores two rows.
Deleting the question (or its document, or the collection) deletes its attempts.
"""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Attempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "attempts"
    __table_args__ = (
        # Composite FK: an attempt's owner must equal its collection's owner.
        ForeignKeyConstraint(
            ["collection_id", "owner_id"],
            ["collections.id", "collections.owner_id"],
            ondelete="CASCADE",
            name="fk_attempts_collection_owner",
        ),
        CheckConstraint("score >= 0 AND score <= 1", name="score_range"),
        Index("ix_attempts_owner_id_collection_id", "owner_id", "collection_id"),
        Index("ix_attempts_question_id", "question_id"),
    )

    collection_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    selected_index: Mapped[int | None] = mapped_column(Integer, nullable=True)  # MCQ only
    response_text: Mapped[str | None] = mapped_column(Text, nullable=True)  # short answer only
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)  # 0.0 to 1.0