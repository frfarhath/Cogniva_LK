# backend/app/services/collections.py
"""Collection business rules. Everything is scoped to the authenticated owner."""

import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Collection, User
from app.repositories import collections as collections_repo
from app.retrieval.faiss_store import CollectionIndexStore
from app.storage.files import DocumentStorage


class CollectionNameTakenError(ConflictError):
    code = "collection_name_taken"
    default_message = "You already have a collection with this name."


def _require(db: Session, user: User, collection_id: uuid.UUID) -> Collection:
    """Foreign and missing collections look identical (404) so IDs cannot be probed."""
    collection = collections_repo.get_owned(db, user.id, collection_id)
    if collection is None:
        raise NotFoundError("Collection not found.")
    return collection


def create_collection(
    db: Session, user: User, *, name: str, description: str | None
) -> tuple[Collection, int]:
    try:
        collection = collections_repo.add(db, user.id, name, description or None)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise CollectionNameTakenError() from None
    return collection, 0


def list_collections(
    db: Session, user: User, *, limit: int, offset: int
) -> tuple[list[tuple[Collection, int]], int]:
    return collections_repo.list_with_counts(db, user.id, limit=limit, offset=offset)


def get_collection(db: Session, user: User, collection_id: uuid.UUID) -> tuple[Collection, int]:
    collection = _require(db, user, collection_id)
    return collection, collections_repo.document_count(db, collection.id)


def update_collection(
    db: Session, user: User, collection_id: uuid.UUID, changes: dict[str, Any]
) -> tuple[Collection, int]:
    collection = _require(db, user, collection_id)
    if "name" in changes:
        collection.name = changes["name"]
    if "description" in changes:
        collection.description = changes["description"] or None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise CollectionNameTakenError() from None
    db.refresh(collection)
    return collection, collections_repo.document_count(db, collection.id)


def delete_collection(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    *,
    storage: DocumentStorage,
    index_store: CollectionIndexStore | None = None,
) -> None:
    """Delete the collection and everything in it, then its files and search index.

    The database commit comes first: if file removal fails afterwards we are left with harmless
    orphan files rather than rows that point at missing files.
    """
    collection = _require(db, user, collection_id)
    collections_repo.delete_by_id(db, collection.id)
    db.commit()
    storage.delete_collection_files(collection_id)
    if index_store is not None:
        index_store.delete(collection_id)