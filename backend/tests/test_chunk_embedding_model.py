# backend/tests/test_chunk_embedding_model.py
"""Constraints on chunk_embeddings (SQLite with foreign keys on)."""

import numpy as np
import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.embeddings.vectors import vector_to_bytes
from app.models import Chunk, ChunkEmbedding, DocumentPage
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


def make_chunk(session):
    _, collection = make_user_and_collection(session)
    document = make_document(collection)
    session.add(document)
    session.flush()
    session.add(DocumentPage(document_id=document.id, page_number=1, content="t", char_count=1))
    session.flush()
    chunk = Chunk(document_id=document.id, chunk_index=0, page_number=1, content="t", char_count=1)
    session.add(chunk)
    session.flush()
    return document, chunk


def embedding(chunk, dimension=4, blob_size=None):
    if blob_size is not None:
        blob = b"\x00" * blob_size
    else:
        blob = vector_to_bytes(np.ones(dimension, dtype=np.float32))

    return ChunkEmbedding(
        chunk_id=chunk.id,
        model_name="m",
        dimension=dimension,
        vector=blob,
    )


def test_embedding_roundtrip(session):
    _, chunk = make_chunk(session)
    session.add(embedding(chunk))
    session.commit()
    assert session.scalars(select(ChunkEmbedding)).one().dimension == 4


@pytest.mark.parametrize("kwargs", [{"blob_size": 15}, {"dimension": 0, "blob_size": 0}])
def test_wrong_vector_size_or_dimension_is_rejected(session, kwargs):
    _, chunk = make_chunk(session)
    session.add(embedding(chunk, **kwargs))
    with pytest.raises(IntegrityError):
        session.flush()


def test_one_embedding_per_chunk(session):
    _, chunk = make_chunk(session)
    session.add(embedding(chunk))
    session.flush()
    session.add(embedding(chunk))
    with pytest.raises(IntegrityError):
        session.flush()


def test_embeddings_are_deleted_with_their_document(session):
    document, chunk = make_chunk(session)
    session.add(embedding(chunk))
    session.commit()
    session.delete(document)
    session.commit()
    assert session.scalar(select(func.count()).select_from(ChunkEmbedding)) == 0