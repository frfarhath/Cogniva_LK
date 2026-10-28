# backend/tests/test_topic_models.py
"""Constraints on document_sections, topics and topic_aliases (SQLite with foreign keys on).

The real target is PostgreSQL via Alembic; these tests only check the constraints we declared.
"""

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Collection, DocumentSection, Topic, TopicAlias, User
from tests.test_models import make_document, make_user_and_collection


@pytest.fixture
def session():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


def make_topic(collection: Collection, name="Cells") -> Topic:
    return Topic(
        collection_id=collection.id,
        owner_id=collection.owner_id,
        name=name,
        normalized_name=name.casefold(),
    )


def make_section(document, ordinal=0, start=1, end=2, method="outline") -> DocumentSection:
    return DocumentSection(
        document_id=document.id,
        ordinal=ordinal,
        title="Cells",
        normalized_title="cells",
        level=1,
        start_page=start,
        end_page=end,
        method=method,
    )


def count(session, model) -> int:
    return session.scalar(select(func.count()).select_from(model))


def test_sections_are_deleted_with_their_document(session):
    _, collection = make_user_and_collection(session)
    document = make_document(collection)
    session.add(document)
    session.flush()
    session.add(make_section(document))
    session.commit()

    session.delete(document)
    session.commit()
    assert count(session, DocumentSection) == 0


@pytest.mark.parametrize(
    "kwargs",
    [{"start": 0, "end": 1}, {"start": 3, "end": 2}, {"method": "guess"}],
)
def test_invalid_section_values_are_rejected(session, kwargs):
    _, collection = make_user_and_collection(session)
    document = make_document(collection)
    session.add(document)
    session.flush()
    session.add(make_section(document, **kwargs))
    with pytest.raises(IntegrityError):
        session.flush()


def test_section_ordinal_is_unique_per_document(session):
    _, collection = make_user_and_collection(session)
    document = make_document(collection)
    session.add(document)
    session.flush()
    session.add(make_section(document, ordinal=0))
    session.flush()
    session.add(make_section(document, ordinal=0))
    with pytest.raises(IntegrityError):
        session.flush()


def test_topic_owner_must_match_collection_owner(session):
    _, collection = make_user_and_collection(session)
    intruder = User(clerk_user_id="intruder")
    session.add(intruder)
    session.flush()
    topic = make_topic(collection)
    topic.owner_id = intruder.id
    session.add(topic)
    with pytest.raises(IntegrityError):
        session.flush()


def test_topic_name_is_unique_per_collection_only(session):
    user, first = make_user_and_collection(session, "user_1", "Biology")
    second = Collection(owner_id=user.id, name="Chemistry")
    session.add(second)
    session.flush()
    session.add_all([make_topic(first), make_topic(second)])  # same name, other collection: fine
    session.flush()
    session.add(make_topic(first))
    with pytest.raises(IntegrityError):
        session.flush()


def test_alias_is_unique_per_collection(session):
    user, first = make_user_and_collection(session, "user_1", "Biology")
    second = Collection(owner_id=user.id, name="Chemistry")
    session.add(second)
    session.flush()
    topic_a = make_topic(first, "Cells")
    topic_b = make_topic(first, "Genes")
    topic_c = make_topic(second)    
    session.add_all([topic_a, topic_b, topic_c])
    session.flush()

    session.add(TopicAlias(topic_id=topic_a.id, collection_id=first.id, normalized_alias="cells"))
    session.add(TopicAlias(topic_id=topic_c.id, collection_id=second.id, normalized_alias="cells"))
    session.flush()  # same alias in another collection is allowed

    session.add(TopicAlias(topic_id=topic_b.id, collection_id=first.id, normalized_alias="cells"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_alias_collection_must_match_topic_collection(session):
    user, first = make_user_and_collection(session, "user_1", "Biology")
    second = Collection(owner_id=user.id, name="Chemistry")
    session.add(second)
    session.flush()
    topic = make_topic(first)
    session.add(topic)
    session.flush()
    session.add(
        TopicAlias(
          topic_id=topic.id,
          collection_id=second.id,
          normalized_alias="cells",
       )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_deleting_a_collection_removes_topics_and_aliases(session):
    _, collection = make_user_and_collection(session)
    topic = make_topic(collection)
    session.add(topic)
    session.flush()
    session.add(
        TopicAlias(
            topic_id=topic.id,
            collection_id=collection.id,
            normalized_alias="cells",
        )
    )
    session.commit()

    session.delete(collection)
    session.commit()
    assert count(session, Topic) == 0
    assert count(session, TopicAlias) == 0
