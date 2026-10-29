# backend/tests/test_faiss_store.py
"""Per-collection FAISS index: build, search, filtering, atomic swap and failure handling."""

import threading
import uuid

import numpy as np
import pytest

from app.retrieval import faiss_store
from app.retrieval.faiss_store import CollectionIndexStore, IndexStoreError


def unit_vectors(count: int, dim: int = 16, seed: int = 0) -> np.ndarray:
    matrix = np.random.default_rng(seed).normal(size=(count, dim)).astype(np.float32)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def new_ids(count: int) -> list[uuid.UUID]:
    return [uuid.uuid4() for _ in range(count)]


@pytest.fixture
def store(tmp_path):
    return CollectionIndexStore(tmp_path / "faiss")


@pytest.fixture
def collection_id():
    return uuid.uuid4()


def files_of(store, collection_id) -> set[str]:
    return {path.name for path in (store._root / str(collection_id)).iterdir()}


def test_nearest_vector_is_found_first(store, collection_id):
    vectors, ids = unit_vectors(30), new_ids(30)
    info = store.build(collection_id, ids, vectors, model_name="m")
    assert (info.count, info.dimension, info.model_name) == (30, 16, "m")

    hits = store.search(collection_id, vectors[7], top_k=3)
    assert hits[0].chunk_id == ids[7]
    assert hits[0].score == pytest.approx(1.0, abs=1e-4)
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)
    assert len(hits) == 3


def test_top_k_larger_than_the_index_returns_everything(store, collection_id):
    vectors, ids = unit_vectors(4), new_ids(4)
    store.build(collection_id, ids, vectors, model_name="m")
    assert len(store.search(collection_id, vectors[0], top_k=50)) == 4


def test_search_without_an_index_returns_nothing(store, collection_id):
    assert store.search(collection_id, unit_vectors(1)[0], top_k=3) == []
    assert store.info(collection_id) is None


def test_allowed_ids_limit_the_results_even_when_they_rank_low(store, collection_id):
    vectors, ids = unit_vectors(100), new_ids(100)
    store.build(collection_id, ids, vectors, model_name="m")
    allowed = {ids[1], ids[2], ids[3]}

    hits = store.search(collection_id, vectors[50], top_k=5, allowed_chunk_ids=allowed)

    assert {h.chunk_id for h in hits} == allowed
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_allowed_ids_respect_top_k(store, collection_id):
    vectors, ids = unit_vectors(60), new_ids(60)
    store.build(collection_id, ids, vectors, model_name="m")
    hits = store.search(collection_id, vectors[5], top_k=2, allowed_chunk_ids=set(ids[:20]))
    assert len(hits) == 2 and all(h.chunk_id in set(ids[:20]) for h in hits)


def test_empty_allowed_set_returns_nothing(store, collection_id):
    store.build(collection_id, new_ids(5), unit_vectors(5), model_name="m")
    assert store.search(collection_id, unit_vectors(1)[0], top_k=3, allowed_chunk_ids=set()) == []


def test_rebuild_replaces_the_index_and_removes_old_files(store, collection_id):
    first = store.build(collection_id, new_ids(10), unit_vectors(10, seed=1), model_name="m")
    second_ids, second_vectors = new_ids(5), unit_vectors(5, seed=2)
    second = store.build(collection_id, second_ids, second_vectors, model_name="m")

    assert second.build_id != first.build_id and second.count == 5
    assert files_of(store, collection_id) == {
        "current.json",
        f"{second.build_id}.faiss",
        f"{second.build_id}.ids.json",
    }
    hits = store.search(collection_id, second_vectors[0], top_k=10)
    assert {h.chunk_id for h in hits} == set(second_ids)


def test_a_failed_build_keeps_the_old_index(store, collection_id, monkeypatch):
    ids, vectors = new_ids(10), unit_vectors(10)
    before = store.build(collection_id, ids, vectors, model_name="m")
    files_before = files_of(store, collection_id)

    def boom(*_args, **_kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(faiss_store.faiss, "write_index", boom)
    with pytest.raises(RuntimeError):
        store.build(collection_id, new_ids(3), unit_vectors(3, seed=5), model_name="m")
    monkeypatch.undo()

    assert store.info(collection_id) == before
    assert files_of(store, collection_id) == files_before
    assert store.search(collection_id, vectors[2], top_k=1)[0].chunk_id == ids[2]


def test_index_survives_a_restart(store, collection_id, tmp_path):
    ids, vectors = new_ids(8), unit_vectors(8)
    store.build(collection_id, ids, vectors, model_name="m")
    reopened = CollectionIndexStore(tmp_path / "faiss")
    assert reopened.search(collection_id, vectors[3], top_k=1)[0].chunk_id == ids[3]


def test_a_damaged_index_file_is_reported(store, collection_id, tmp_path):
    info = store.build(collection_id, new_ids(5), unit_vectors(5), model_name="m")
    (tmp_path / "faiss" / str(collection_id) / f"{info.build_id}.faiss").write_bytes(b"junk")
    reopened = CollectionIndexStore(tmp_path / "faiss")
    with pytest.raises(IndexStoreError):
        reopened.search(collection_id, unit_vectors(1)[0], top_k=1)


def test_query_of_the_wrong_size_is_rejected(store, collection_id):
    store.build(collection_id, new_ids(5), unit_vectors(5, dim=16), model_name="m")
    with pytest.raises(IndexStoreError):
        store.search(collection_id, np.ones(8, dtype=np.float32), top_k=1)


def test_delete_removes_the_files(store, collection_id):
    store.build(collection_id, new_ids(5), unit_vectors(5), model_name="m")
    store.delete(collection_id)
    assert store.info(collection_id) is None
    assert not (store._root / str(collection_id)).exists()


@pytest.mark.parametrize(
    "ids, vectors",
    [
        (new_ids(3), unit_vectors(2)),
        (new_ids(2), np.ones(2, dtype=np.float32)),
        (new_ids(2), np.array([[1.0, np.nan], [0.0, 1.0]], dtype=np.float32)),
    ],
)
def test_invalid_build_input_is_rejected(store, collection_id, ids, vectors):
    with pytest.raises(ValueError):
        store.build(collection_id, ids, vectors, model_name="m")


def test_duplicate_chunk_ids_are_rejected(store, collection_id):
    same = uuid.uuid4()
    with pytest.raises(ValueError):
        store.build(collection_id, [same, same], unit_vectors(2), model_name="m")


def test_searching_while_rebuilding_never_fails(store, collection_id):
    vectors, ids = unit_vectors(50), new_ids(50)
    store.build(collection_id, ids, vectors, model_name="m")
    errors: list[Exception] = []
    stop = threading.Event()

    def reader():
        try:
            while not stop.is_set():
                store.search(collection_id, vectors[0], top_k=3)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=reader) for _ in range(4)]
    for thread in threads:
        thread.start()
    for _ in range(5):
        store.build(collection_id, ids, vectors, model_name="m")
    stop.set()
    for thread in threads:
        thread.join()
    assert errors == []