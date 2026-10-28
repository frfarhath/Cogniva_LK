# backend/app/services/topics.py
"""Topic rules: derive a collection's topics from its documents' sections.

A section belongs to the topic that owns an alias equal to the section's normalized title.
refresh_collection() makes sure every title has an alias, creates topics for new titles, and
removes automatic topics that no section uses any more. Topics a person renamed are kept.
It is idempotent: running it twice changes nothing the second time.
"""

import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.repositories import topics as topics_repo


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
        total=len(by_name) - len(removable),
    )