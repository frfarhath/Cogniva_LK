# backend/app/services/topics.py
"""Topic rules: derive a collection's topics from its documents' sections, and edit them.

A section belongs to the topic that owns an alias equal to the section's normalized title.
refresh_collection() makes sure every title has an alias, creates topics for new titles, and
removes automatic topics that no section uses any more. Topics a person renamed or merged into
are kept. It is idempotent: running it twice changes nothing the second time.

Everything that changes topics (refresh, rename, merge) first locks the collection row, so they
never run at the same time for one collection.
"""

import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Row
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.ingestion.structure import normalize_title
from app.models import Topic, User
from app.repositories import collections as collections_repo
from app.repositories import documents as documents_repo
from app.repositories import topics as topics_repo


class TopicNameTakenError(ConflictError):
    code = "topic_name_taken"
    default_message = "Another topic in this collection already uses this name."


class InvalidTopicNameError(AppError):
    status_code = 422
    code = "invalid_topic_name"
    default_message = "The topic name must contain letters or digits."


class InvalidMergeError(AppError):
    status_code = 400
    code = "invalid_merge"
    default_message = "These topics cannot be merged."


@dataclass(frozen=True, slots=True)
class RefreshResult:
    created: int
    removed: int
    total: int


def _display_title(spellings: Counter[str]) -> str:
    """The most common spelling; ties go to the shorter, then alphabetically first."""
    return min(spellings.items(), key=lambda item: (-item[1], len(item[0]), item[0]))[0]


def refresh_collection(db: Session, collection_id: uuid.UUID) -> RefreshResult:
    """Bring the collection's topics in line with its sections. The caller commits.

    Raises NotFoundError if the collection no longer exists.
    """
    owner_id = topics_repo.lock_collection_owner(db, collection_id)
    if owner_id is None:
        raise NotFoundError("Collection not found.")

    spellings: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for normalized, title in topics_repo.section_titles(db, collection_id):
        spellings[normalized][title] += 1

    aliases = topics_repo.alias_map(db, collection_id)
    by_name = topics_repo.topics_by_normalized_name(db, collection_id)

    created = 0
    for normalized in sorted(spellings):
        if normalized in aliases:
            continue
        topic = by_name.get(normalized)
        if topic is None:
            topic = topics_repo.add_topic(
                db, collection_id, owner_id, _display_title(spellings[normalized]), normalized
            )
            by_name[normalized] = topic
            created += 1
        topics_repo.add_alias(db, topic.id, collection_id, normalized)
        aliases[normalized] = topic.id

    used = {aliases[normalized] for normalized in spellings}
    removable = [
        topic.id for topic in by_name.values() if topic.id not in used and not topic.is_user_edited
    ]
    topics_repo.delete_topics(db, removable)
    return RefreshResult(
        created=created, 
        removed=len(removable), 
        total=len(by_name) - len(removable)
    )


# ---- API-facing operations (all owner-scoped) ----


def _require(db: Session, user: User, topic_id: uuid.UUID, *, lock: bool = False) -> Topic:
    """Foreign and missing topics look identical (404). lock=True also locks the collection."""
    topic = topics_repo.get_owned(db, user.id, topic_id)
    if topic is None:
        raise NotFoundError("Topic not found.")
    if lock:
        topics_repo.lock_collection_owner(db, topic.collection_id)
        topic = topics_repo.get_owned(db, user.id, topic_id, fresh=True)  # may have changed
        if topic is None:
            raise NotFoundError("Topic not found.")
    return topic


def _require_collection(db: Session, user: User, collection_id: uuid.UUID) -> None:
    if collections_repo.get_owned(db, user.id, collection_id) is None:
        raise NotFoundError("Collection not found.")


def list_topics(
    db: Session, user: User, collection_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[tuple[Topic, int, int]], int]:
    _require_collection(db, user, collection_id)
    return topics_repo.list_with_counts(db, collection_id, limit=limit, offset=offset)


def get_topic(db: Session, user: User, topic_id: uuid.UUID) -> tuple[Topic, int, int]:
    _require(db, user, topic_id)
    row = topics_repo.get_with_counts(db, topic_id)
    if row is None:
        raise NotFoundError("Topic not found.")
    return row


def list_sources(
    db: Session, user: User, topic_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[Row[Any]], int]:
    _require(db, user, topic_id)
    return topics_repo.list_sources(db, topic_id, limit=limit, offset=offset)


def document_topics(db: Session, user: User, document_id: uuid.UUID) -> list[Row[Any]]:
    document = documents_repo.get_owned(db, user.id, document_id)
    if document is None:
        raise NotFoundError("Document not found.")
    return topics_repo.document_topics(db, document.id, document.collection_id)


def refresh_for_user(db: Session, user: User, collection_id: uuid.UUID) -> RefreshResult:
    _require_collection(db, user, collection_id)
    result = refresh_collection(db, collection_id)
    db.commit()
    return result


def rename_topic(
    db: Session, user: User, topic_id: uuid.UUID, name: str
) -> tuple[Topic, int, int]:
    normalized = normalize_title(name)
    if not any(character.isalnum() for character in normalized):
        raise InvalidTopicNameError()

    topic = _require(db, user, topic_id, lock=True)
    clash = topics_repo.topic_by_normalized_name(db, topic.collection_id, normalized)
    if clash is not None and clash.id != topic.id:
        raise TopicNameTakenError()
    owner = topics_repo.alias_owner(db, topic.collection_id, normalized)
    if owner is not None and owner != topic.id:
        raise TopicNameTakenError()

    try:
        topic.name = name
        topic.normalized_name = normalized
        topic.is_user_edited = True
        if owner is None:
            # Future sections with the new name join this topic. Old aliases stay, so
            # reprocessing never recreates the old name.
            topics_repo.add_alias(db, topic.id, topic.collection_id, normalized)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise TopicNameTakenError() from None
    return get_topic(db, user, topic_id)


def merge_topics(
    db: Session, user: User, source_id: uuid.UUID, target_id: uuid.UUID
) -> tuple[Topic, int, int]:
    """Move all of the source topic's titles to the target topic and delete the source."""
    if source_id == target_id:
        raise InvalidMergeError("A topic cannot be merged into itself.")
    source = _require(db, user, source_id)
    target = _require(db, user, target_id)
    if source.collection_id != target.collection_id:
        raise InvalidMergeError("Both topics must belong to the same collection.")

    source = _require(db, user, source_id, lock=True)
    target = topics_repo.get_owned(db, user.id, target_id, fresh=True)
    if target is None:
        raise NotFoundError("Topic not found.")

    topics_repo.move_aliases(db, source.id, target.id)
    if topics_repo.alias_owner(db, source.collection_id, source.normalized_name) is None:
        topics_repo.add_alias(db, target.id, source.collection_id, source.normalized_name)
    target.is_user_edited = True  # a merge is a deliberate choice: keep the target
    topics_repo.delete_topics(db, [source.id])
    db.commit()
    return get_topic(db, user, target_id)