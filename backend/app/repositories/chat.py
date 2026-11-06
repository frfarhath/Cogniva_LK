# backend/app/repositories/chat.py
"""Persistence for document chat messages. Every read is owner-scoped."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import ChatMessage


def add_pair(db: Session, first: ChatMessage, second: ChatMessage) -> None:
    """Insert both messages of one exchange and flush (the caller commits)."""
    db.add_all([first, second])
    db.flush()


def get_owned(db: Session, owner_id: uuid.UUID, message_id: uuid.UUID) -> ChatMessage | None:
    return db.scalar(
        select(ChatMessage).where(ChatMessage.id == message_id, ChatMessage.owner_id == owner_id)
    )


def list_for_document(
    db: Session, owner_id: uuid.UUID, document_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[ChatMessage], int]:
    """One page of the conversation, oldest first, plus the total."""
    filters = [ChatMessage.owner_id == owner_id, ChatMessage.document_id == document_id]
    items = list(
        db.scalars(
            select(ChatMessage)
            .where(*filters)
            .order_by(ChatMessage.created_at, ChatMessage.id)
            .limit(limit)
            .offset(offset)
        )
    )
    total = db.scalar(select(func.count()).select_from(ChatMessage).where(*filters))
    return items, int(total or 0)


def recent_before(
    db: Session,
    owner_id: uuid.UUID,
    document_id: uuid.UUID,
    *,
    before: datetime | None,
    limit: int,
) -> list[ChatMessage]:
    """The last `limit` messages (strictly before `before` when given), oldest first."""
    statement = select(ChatMessage).where(
        ChatMessage.owner_id == owner_id, ChatMessage.document_id == document_id
    )
    if before is not None:
        statement = statement.where(ChatMessage.created_at < before)
    rows = list(
        db.scalars(
            statement.order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(limit)
        )
    )
    rows.reverse()
    return rows


def delete_from(
    db: Session, owner_id: uuid.UUID, document_id: uuid.UUID, created_at: datetime
) -> int:
    """Delete the message created at `created_at` and every later one of the document."""
    result = db.execute(
        delete(ChatMessage).where(
            ChatMessage.owner_id == owner_id,
            ChatMessage.document_id == document_id,
            ChatMessage.created_at >= created_at,
        )
    )
    return int(result.rowcount or 0)


def delete_for_document(db: Session, owner_id: uuid.UUID, document_id: uuid.UUID) -> int:
    result = db.execute(
        delete(ChatMessage).where(
            ChatMessage.owner_id == owner_id, ChatMessage.document_id == document_id
        )
    )
    return int(result.rowcount or 0)
