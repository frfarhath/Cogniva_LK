# backend/app/storage/files.py
"""Local-disk storage for original PDFs.

Safety rules:
  * Paths are built only from server-generated values (a collection UUID and a random hex name).
    Client-supplied filenames never touch the filesystem.
  * Uploads are streamed to a temporary file inside the storage root, then moved into place with
    an atomic os.replace (same filesystem), so a crash never leaves a half-written document.
  * Every resolved path is checked to stay inside the storage root.
"""

import hashlib
import logging
import os
import re
import shutil
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

logger = logging.getLogger(__name__)

READ_BLOCK_BYTES = 1024 * 1024
HEAD_BYTES = 1024
_STORED_NAME_RE = re.compile(r"[0-9a-f]{32}\.pdf")


class UploadTooLargeError(Exception):
    """The uploaded stream exceeded the allowed size."""


@dataclass(frozen=True, slots=True)
class StagedFile:
    """An upload that was fully written to a temporary file."""

    path: Path
    size_bytes: int
    sha256: str
    head: bytes  # first bytes, used for the PDF signature check


class DocumentStorage:
    def __init__(self, root: Path) -> None:
        self._root = Path(root).resolve()
        self._tmp = self._root / ".tmp"

    @property
    def root(self) -> Path:
        return self._root

    def stage_upload(self, stream: BinaryIO, *, max_bytes: int) -> StagedFile:
        """Copy a stream to a temp file, computing size and SHA-256 and enforcing max_bytes."""
        self._tmp.mkdir(parents=True, exist_ok=True)
        path = self._tmp / f"{uuid.uuid4().hex}.part"
        digest = hashlib.sha256()
        head = bytearray()
        size = 0
        try:
            with path.open("wb") as out:
                while block := stream.read(READ_BLOCK_BYTES):
                    size += len(block)
                    if size > max_bytes:
                        raise UploadTooLargeError
                    if len(head) < HEAD_BYTES:
                        head.extend(block[: HEAD_BYTES - len(head)])
                    digest.update(block)
                    out.write(block)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return StagedFile(path=path, size_bytes=size, sha256=digest.hexdigest(), head=bytes(head))

    def discard(self, path: Path) -> None:
        """Delete a staged file if it still exists."""
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("staged_file_cleanup_failed", extra={"file": path.name})

    def document_path(self, collection_id: uuid.UUID, stored_filename: str) -> Path:
        """Absolute path of a stored document. Rejects anything that is not our own naming."""
        if not _STORED_NAME_RE.fullmatch(stored_filename):
            raise ValueError("Invalid stored filename.")
        path = (self._root / str(collection_id) / stored_filename).resolve()
        if not path.is_relative_to(self._root):
            raise ValueError("Path escapes the storage root.")
        return path

    def promote(self, staged: StagedFile, collection_id: uuid.UUID, stored_filename: str) -> Path:
        """Atomically move a staged upload to its final location."""
        destination = self.document_path(collection_id, stored_filename)
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged.path, destination)
        return destination

    def delete_document_file(self, collection_id: uuid.UUID, stored_filename: str) -> None:
        try:
            self.document_path(collection_id, stored_filename).unlink(missing_ok=True)
        except (OSError, ValueError):
            logger.warning(
                "document_file_delete_failed", extra={"collection_id": str(collection_id)}
            )
    def delete_collection_files(self, collection_id: uuid.UUID) -> None:
        """Remove a collection's whole directory. The path comes from a UUID, never user text."""
        shutil.rmtree(self._root / str(collection_id), ignore_errors=True)

    def cleanup_stale_tmp(self, max_age_seconds: int = 3600) -> int:
        """Remove abandoned temporary files (for example after a crash). Returns the count."""
        if not self._tmp.is_dir():
            return 0
        cutoff = time.time() - max_age_seconds
        removed = 0
        for entry in self._tmp.iterdir():
            try:
                if entry.is_file() and entry.stat().st_mtime < cutoff:
                    entry.unlink()
                    removed += 1
            except OSError:
                logger.warning("tmp_cleanup_failed", extra={"file": entry.name})
        return removed