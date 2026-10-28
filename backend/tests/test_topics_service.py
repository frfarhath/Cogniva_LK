# backend/tests/test_topics_service.py
"""Topic refresh rules against an in-memory database (SQLite, foreign keys on)."""

import uuid

import pytest
from sqlalchemy import create_engine, delete, event, func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.base import Base
from app.models import DocumentSection, Topic, TopicAlias
from app.services.topics import refresh_collection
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


def add_document(session, collection, number):
    document = make_document(collection, sha=f"{number:064x}", name=f"f{number}")
    session.add(document)
    session.flush()
    return document


def add_sections(session, document, titles):
    for index, title in enumerate(titles):
        session.add(
            DocumentSection(
                document_id=document.id,
                ordinal=index,
                title=title,
                normalized_title=title.casefold(),
                level=1,
                start_page=index + 1,
                end_page=index + 1,
                method="outline",
            )
        )
    session.flush()


def topic_names(session):
    return sorted(session.scalars(select(Topic.name)))


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_one_topic_per_distinct_title_and_refresh_is_idempotent(session):
    _, collection = make_user_and_collection(session)
    add_sections(session, add_document(session, collection, 1), ["Cells", "Genetics"])
    add_sections(session, add_document(session, collection, 2), ["Cells"])

    first = refresh_collection(session, collection.id)
    assert (first.created, first.removed, first.total) == (2, 0, 2)
    assert topic_names(session) == ["Cells", "Genetics"]
    assert count(session, TopicAlias) == 2

    second = refresh_collection(session, collection.id)
    assert (second.created, second.removed, second.total) == (0, 0, 2)


def test_display_name_is_the_most_common_spelling(session):
    _, collection = make_user_and_collection(session)
    for number, title in enumerate(["Cell Biology", "Cell Biology", "cell biology"], start=1):
        add_sections(session, add_document(session, collection, number), [title])
    refresh_collection(session, collection.id)
    assert topic_names(session) == ["Cell Biology"]


def test_renamed_topic_keeps_its_aliases_and_is_not_duplicated(session):
    _, collection = make_user_and_collection(session)
    add_sections(session, add_document(session, collection, 1), ["Cells"])
    refresh_collection(session, collection.id)

    topic = session.scalars(select(Topic)).one()
    topic.name = "Cell Biology"
    topic.normalized_name = "cell biology"
    topic.is_user_edited = True
    session.flush()

    result = refresh_collection(session, collection.id)
    assert result.created == 0
    assert topic_names(session) == ["Cell Biology"]


def test_a_merged_alias_points_at_the_target_topic(session):
    _, collection = make_user_and_collection(session)
    add_sections(session, add_document(session, collection, 1), ["Cells", "Genes"])
    refresh_collection(session, collection.id)

    cells = session.scalars(select(Topic).where(Topic.name == "Cells")).one()
    genes = session.scalars(select(Topic).where(Topic.name == "Genes")).one()
    alias = session.scalars(select(TopicAlias).where(TopicAlias.normalized_alias == "genes")).one()
    alias.topic_id = cells.id  # what a merge will do
    session.flush()
    session.execute(delete(Topic).where(Topic.id == genes.id))

    result = refresh_collection(session, collection.id)
    assert (result.created, result.removed) == (0, 0)
    assert topic_names(session) == ["Cells"]


def test_unused_automatic_topics_are_removed_but_edited_ones_stay(session):
    _, collection = make_user_and_collection(session)
    add_sections(session, add_document(session, collection, 1), ["Cells", "Genetics"])
    refresh_collection(session, collection.id)

    genetics = session.scalars(select(Topic).where(Topic.name == "Genetics")).one()
    genetics.is_user_edited = True
    session.flush()
    session.execute(delete(DocumentSection))

    result = refresh_collection(session, collection.id)
    assert (result.removed, result.total) == (1, 1)
    assert topic_names(session) == ["Genetics"]
    assert count(session, TopicAlias) == 1  # the removed topic's alias went with it


def test_new_title_matching_an_existing_topic_name_gets_an_alias(session):
    _, collection = make_user_and_collection(session)
    topic = Topic(
        collection_id=collection.id,
        owner_id=collection.owner_id,
        name="Cells",
        normalized_name="cells",
        is_user_edited=True,
    )
    session.add(topic)
    session.flush()
    add_sections(session, add_document(session, collection, 1), ["Cells"])

    result = refresh_collection(session, collection.id)
    assert result.created == 0
    assert count(session, Topic) == 1
    alias = session.scalars(select(TopicAlias)).one()
    assert alias.topic_id == topic.id


def test_unknown_collection_is_reported(session):
    with pytest.raises(NotFoundError):
        refresh_collection(session, uuid.uuid4())