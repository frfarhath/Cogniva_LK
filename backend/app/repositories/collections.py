# backend/app/repositories/collections.py
"""Persistence for collections. Every lookup is scoped to the owner."""

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Collection, Document


def get_owned(db: Session, owner_id: uuid.UUID, collection_id: uuid.UUID) -> Collection | None:
    return db.scalar(
        select(Collection).where(Collection.id == collection_id, Collection.owner_id == owner_id)
    )


def add(db: Session, owner_id: uuid.UUID, name: str, description: str | None) -> Collection:
    """Insert and flush (the caller commits)."""
    collection = Collection(owner_id=owner_id, name=name, description=description)
    db.add(collection)
    db.flush()
    return collection


def document_count(db: Session, collection_id: uuid.UUID) -> int:
    count = db.scalar(
        select(func.count()).select_from(Document).where(Document.collection_id == collection_id)
    )
    return int(count or 0)


def list_with_counts(
    db: Session, owner_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[tuple[Collection, int]], int]:
    """One page of the owner's collections with document counts, plus the total."""
    counts = (
        select(
            Document.collection_id.label("collection_id"),
            func.count(Document.id).label("document_count"),
        )
        .where(Document.owner_id == owner_id)
        .group_by(Document.collection_id)
        .subquery()
    )
    statement = (
        select(Collection, func.coalesce(counts.c.document_count, 0))
        .outerjoin(counts, counts.c.collection_id == Collection.id)
        .where(Collection.owner_id == owner_id)
        .order_by(Collection.created_at.desc(), Collection.id)
        .limit(limit)
        .offset(offset)
    )
    rows = [(collection, int(count)) for collection, count in db.execute(statement).all()]
    total = db.scalar(
        select(func.count()).select_from(Collection).where(Collection.owner_id == owner_id)
    )
    return rows, int(total or 0)


def delete_by_id(db: Session, collection_id: uuid.UUID) -> None:
    """Delete a collection; the database cascades to documents, pages and chunks."""
    db.execute(delete(Collection).where(Collection.id == collection_id))