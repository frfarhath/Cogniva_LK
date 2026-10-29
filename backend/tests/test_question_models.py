# backend/tests/test_question_models.py
"""Constraints on the questions table (SQLite with foreign keys on)."""

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Chunk, DocumentPage, Question, User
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


def setup_document(session):
    _, collection = make_user_and_collection(session)
    document = make_document(collection)
    session.add(document)
    session.flush()
    return collection, document


def make_question(collection, document, **overrides) -> Question:
    values = {
        "collection_id": collection.id,
        "owner_id": collection.owner_id,
        "document_id": document.id,
        "page_number": 1,
        "kind": "mcq",
        "question_text": "Which organelle makes energy?",
        "options": ["a", "b", "c", "d"],
        "correct_index": 0,
        "answer_text": "a",
        "explanation": "Because.",
        "source_excerpt": "text",
        "fingerprint": "f" * 64,
        "model_name": "m",
    }
    values.update(overrides)
    return Question(**values)


def count(session) -> int:
    return session.scalar(select(func.count()).select_from(Question))


def test_question_roundtrip(session):
    collection, document = setup_document(session)
    session.add(make_question(collection, document))
    session.commit()
    stored = session.scalars(select(Question)).one()
    assert stored.options == ["a", "b", "c", "d"] and stored.chunk_id is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"correct_index": None},
        {"correct_index": 4},
        {"kind": "essay"},
        {"page_number": 0},
    ],
)
def test_invalid_values_are_rejected(session, overrides):
    collection, document = setup_document(session)
    session.add(make_question(collection, document, **overrides))
    with pytest.raises(IntegrityError):
        session.flush()


def test_short_answer_needs_no_correct_index(session):
    collection, document = setup_document(session)
    session.add(
        make_question(collection, document, kind="short_answer", options=None, correct_index=None)
    )
    session.flush()


def test_fingerprint_is_unique_per_collection(session):
    collection, document = setup_document(session)
    session.add(make_question(collection, document))
    session.flush()
    session.add(make_question(collection, document))
    with pytest.raises(IntegrityError):
        session.flush()


def test_owner_must_match_collection_owner(session):
    collection, document = setup_document(session)
    intruder = User(clerk_user_id="intruder")
    session.add(intruder)
    session.flush()
    session.add(make_question(collection, document, owner_id=intruder.id))
    with pytest.raises(IntegrityError):
        session.flush()


def test_questions_are_deleted_with_their_document(session):
    collection, document = setup_document(session)
    session.add(make_question(collection, document))
    session.commit()
    session.delete(document)
    session.commit()
    assert count(session) == 0


def test_deleting_a_chunk_keeps_the_question_and_clears_the_link(session):
    collection, document = setup_document(session)
    session.add(DocumentPage(document_id=document.id, page_number=1, content="t", char_count=1))
    session.flush()
    chunk = Chunk(document_id=document.id, chunk_index=0, page_number=1, content="t", char_count=1)
    session.add(chunk)
    session.flush()
    question = make_question(collection, document, chunk_id=chunk.id)
    session.add(question)
    session.commit()

    session.delete(chunk)
    session.commit()
    session.refresh(question)
    assert question.chunk_id is None and count(session) == 1