# backend/tests/test_storage.py
"""File storage: streaming, hashing, atomic placement, safety."""

import hashlib
import io
import os
import time
import uuid

import pytest

from app.storage.files import DocumentStorage, UploadTooLargeError


@pytest.fixture
def storage(tmp_path):
    return DocumentStorage(tmp_path / "storage")


def tmp_files(storage: DocumentStorage):
    tmp_dir = storage.root / ".tmp"
    return list(tmp_dir.iterdir()) if tmp_dir.exists() else []


def test_stage_upload_computes_size_hash_and_head(storage):
    data = b"%PDF-1.7\n" + b"x" * 5000
    staged = storage.stage_upload(io.BytesIO(data), max_bytes=10_000)
    assert staged.size_bytes == len(data)
    assert staged.sha256 == hashlib.sha256(data).hexdigest()
    assert staged.head.startswith(b"%PDF-")
    assert len(staged.head) == 1024
    assert staged.path.read_bytes() == data


def test_oversized_upload_is_rejected_and_leaves_nothing_behind(storage):
    with pytest.raises(UploadTooLargeError):
        storage.stage_upload(io.BytesIO(b"x" * 2000), max_bytes=1000)
    assert tmp_files(storage) == []


def test_promote_moves_file_atomically_into_collection_directory(storage):
    collection_id = uuid.uuid4()
    name = f"{uuid.uuid4().hex}.pdf"
    staged = storage.stage_upload(io.BytesIO(b"%PDF-data"), max_bytes=1000)

    destination = storage.promote(staged, collection_id, name)

    assert destination.read_bytes() == b"%PDF-data"
    assert destination == storage.document_path(collection_id, name)
    assert not staged.path.exists()


@pytest.mark.parametrize(
    "bad_name",
    ["../../etc/passwd", "..\\evil.pdf", "report.pdf", "A" * 32 + ".pdf", f"{'a' * 32}.exe"],
)
def test_document_path_rejects_names_we_did_not_generate(storage, bad_name):
    with pytest.raises(ValueError):
        storage.document_path(uuid.uuid4(), bad_name)


def test_delete_document_file_and_collection_directory(storage):
    collection_id = uuid.uuid4()
    names = [f"{uuid.uuid4().hex}.pdf" for _ in range(2)]
    for name in names:
        storage.promote(
            storage.stage_upload(io.BytesIO(b"%PDF-x"), max_bytes=100), collection_id, name
        )

    storage.delete_document_file(collection_id, names[0])
    assert not storage.document_path(collection_id, names[0]).exists()
    assert storage.document_path(collection_id, names[1]).exists()

    storage.delete_collection_files(collection_id)
    assert not (storage.root / str(collection_id)).exists()


def test_cleanup_stale_tmp_removes_only_old_files(storage):
    old = storage.stage_upload(io.BytesIO(b"old"), max_bytes=100)
    fresh = storage.stage_upload(io.BytesIO(b"fresh"), max_bytes=100)
    two_hours_ago = time.time() - 7200
    os.utime(old.path, (two_hours_ago, two_hours_ago))

    assert storage.cleanup_stale_tmp(max_age_seconds=3600) == 1
    assert not old.path.exists()
    assert fresh.path.exists()