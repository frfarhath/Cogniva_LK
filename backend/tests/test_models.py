# backend/tests/test_models.py
"""Schema smoke tests on in-memory SQLite (foreign keys enabled).

These check the constraints we declared. The real target is PostgreSQL via Alembic;
SQLite is used only so these tests need no database server.
"""

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Chunk, Collection, Document, DocumentPage, DocumentStatus, User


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


def make_document(collection: Collection, sha: str = "a" * 64, name: str = "f1") -> Document:
    return Document(
        collection_id=collection.id,
        owner_id=collection.owner_id,
        original_filename="notes.pdf",
        stored_filename=f"{name}.pdf",
        content_type="application/pdf",
        size_bytes=10,
        sha256=sha,
    )


def make_user_and_collection(db: Session, clerk_id="user_1", name="Biology"):
    user = User(clerk_user_id=clerk_id)
    db.add(user)
    db.flush()
    collection = Collection(owner_id=user.id, name=name)
    db.add(collection)
    db.flush()
    return user, collection


def test_provenance_graph_persists(session):
    _, collection = make_user_and_collection(session)
    doc = make_document(collection)
    session.add(doc)
    session.flush()
    session.add(DocumentPage(document_id=doc.id, page_number=3, content="Cells...", char_count=8))
    session.flush()
    
    session.add(
        Chunk(
            document_id=doc.id,
            chunk_index=0,
            page_number=3,
            content="Cells",
            char_count=5,
        )
    )

    chunk = session.scalars(select(Chunk)).one()
    assert chunk.page_number == 3
    assert doc.status == DocumentStatus.PENDING


def test_collection_name_unique_per_owner_only(session):
    make_user_and_collection(session, "user_1", "Biology")
    other = User(clerk_user_id="user_2")
    session.add(other)
    session.flush()
    session.add(Collection(owner_id=other.id, name="Biology"))  # different owner: allowed
    session.flush()

    first_user = session.scalars(select(User).where(User.clerk_user_id == "user_1")).one()
    session.add(Collection(owner_id=first_user.id, name="Biology"))  # same owner: rejected
    with pytest.raises(IntegrityError):
        session.flush()


def test_document_owner_must_match_collection_owner(session):
    _, collection = make_user_and_collection(session)
    intruder = User(clerk_user_id="intruder")
    session.add(intruder)
    session.flush()

    doc = make_document(collection)
    doc.owner_id = intruder.id
    session.add(doc)
    with pytest.raises(IntegrityError):
        session.flush()


def test_duplicate_checksum_in_same_collection_rejected(session):
    _, collection = make_user_and_collection(session)
    session.add(make_document(collection, sha="b" * 64, name="f1"))
    session.flush()
    session.add(make_document(collection, sha="b" * 64, name="f2"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_chunk_must_reference_existing_page(session):
    _, collection = make_user_and_collection(session)
    doc = make_document(collection)
    session.add(doc)
    session.flush()
    session.add(
        Chunk(
            document_id=doc.id,
            chunk_index=0,
            page_number=3,
            content="Cells",
            char_count=5,
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_deleting_collection_cascades_to_documents_pages_chunks(session):
    _, collection = make_user_and_collection(session)
    doc = make_document(collection)
    session.add(doc)
    session.flush()
    session.add(DocumentPage(document_id=doc.id, page_number=1, content="t", char_count=1))
    session.flush()
    session.add(Chunk(document_id=doc.id, chunk_index=0, page_number=1, content="t", char_count=1))
    session.commit()

    session.delete(collection)
    session.commit()

    for model in (Document, DocumentPage, Chunk):
        assert session.scalar(select(func.count()).select_from(model)) == 0
    assert session.scalar(select(func.count()).select_from(User)) == 1  # owner remains