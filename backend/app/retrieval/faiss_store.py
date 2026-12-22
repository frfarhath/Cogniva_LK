
"""Per-collection FAISS indexes with atomic persistence.

Layout under the FAISS directory (one folder per collection UUID):
    current.json             points at the live build and describes it
    <build_id>.faiss         the index (exact inner-product search; vectors are L2-normalized,
                             so the score is cosine similarity)
    <build_id>.ids.json      chunk UUIDs in index order (row i of the index is ids[i])

Rules:
* A build writes new, uniquely named files first and switches current.json last with an
  atomic os.replace. A crash before the switch leaves the old index fully intact; leftover
  files are removed by the next build.
* The index is DERIVED data: the database holds the vectors, so any index can be rebuilt.
* One re-entrant lock per collection serializes builds, deletes and searches (single process).
* Search can be limited to a set of allowed chunk IDs (for example one topic). The index is
  searched with a growing k and post-filtered, so no FAISS selector API is needed.

Limitations: the FAISS file is not fsynced (a power loss may damage it; IndexStoreError is
raised on load and the index can be rebuilt from the database). Locks assume one process.
"""

import json
import logging
import os
import re
import shutil
import threading
import uuid
from collections import OrderedDict
from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from app.retrieval.bm25 import LexicalCache

logger = logging.getLogger(__name__)

CURRENT_FILE = "current.json"
CACHE_SIZE = 8
INITIAL_FILTER_OVERSAMPLE = 4
MIN_FILTER_CANDIDATES = 32

_BUILD_FILE_RE = re.compile(
    r"^(?P<build>[0-9a-f]{32})\.(?:faiss|ids\.json)$"
)


class IndexStoreError(Exception):
    """The index is missing pieces, damaged, or does not fit the request."""


@dataclass(frozen=True, slots=True)
class IndexInfo:
    build_id: str
    model_name: str
    dimension: int
    count: int
    built_at: str


@dataclass(frozen=True, slots=True)
class SearchHit:
    chunk_id: uuid.UUID
    score: float


@dataclass(slots=True)
class _Loaded:
    info: IndexInfo
    index: Any
    chunk_ids: list[uuid.UUID]
    position: dict[uuid.UUID, int]


class CollectionIndexStore:

    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._guard = threading.Lock()
        self._locks: dict[uuid.UUID, threading.RLock] = {}

        self._cache: OrderedDict[uuid.UUID, _Loaded] = OrderedDict()

        # NEW: BM25 lexical cache for keyword-based retrieval.
        self.lexical = LexicalCache()

    # ---- locking and paths ----

    def lock(self, collection_id: uuid.UUID) -> threading.RLock:
        """The collection's lock. Hold it for a multi-step read-then-build sequence."""
        with self._guard:
            return self._locks.setdefault(collection_id, threading.RLock())

    def _directory(self, collection_id: uuid.UUID) -> Path:
        return self._root / str(collection_id)

    # ---- build ----

    @staticmethod
    def _validate(
        chunk_ids: Sequence[uuid.UUID],
        vectors: np.ndarray,
    ) -> np.ndarray:

        matrix = np.ascontiguousarray(vectors, dtype=np.float32)

        if matrix.ndim != 2 or matrix.shape[1] < 1:
            raise ValueError(
                "vectors must be a 2-D array with at least one column."
            )

        if matrix.shape[0] != len(chunk_ids):
            raise ValueError(
                "There must be exactly one chunk id per vector row."
            )

        if len(set(chunk_ids)) != len(chunk_ids):
            raise ValueError("Chunk ids must be unique.")

        if not np.isfinite(matrix).all():
            raise ValueError("vectors contain NaN or infinite values.")

        return matrix

    def build(
        self,
        collection_id: uuid.UUID,
        chunk_ids: Sequence[uuid.UUID],
        vectors: np.ndarray,
        *,
        model_name: str,
    ) -> IndexInfo:
        """Create a new index and make it the live one, atomically."""

        matrix = self._validate(chunk_ids, vectors)

        directory = self._directory(collection_id)
        directory.mkdir(parents=True, exist_ok=True)

        build_id = uuid.uuid4().hex

        index_path = directory / f"{build_id}.faiss"
        ids_path = directory / f"{build_id}.ids.json"

        with self.lock(collection_id):
            try:
                index = faiss.IndexFlatIP(int(matrix.shape[1]))

                if matrix.shape[0]:
                    index.add(matrix)

                faiss.write_index(index, str(index_path))

                _write_json_atomic(
                    ids_path,
                    [str(chunk_id) for chunk_id in chunk_ids],
                )

                info = IndexInfo(
                    build_id=build_id,
                    model_name=model_name,
                    dimension=int(matrix.shape[1]),
                    count=int(matrix.shape[0]),
                    built_at=datetime.now(UTC).isoformat(),
                )

                # Switch to the new build only after both files are ready.
                _write_json_atomic(
                    directory / CURRENT_FILE,
                    asdict(info),
                )

            except BaseException:
                index_path.unlink(missing_ok=True)
                ids_path.unlink(missing_ok=True)
                raise

            self._cache.pop(collection_id, None)

            self._remove_stale_files(
                directory,
                keep=build_id,
            )

        return info

    @staticmethod
    def _remove_stale_files(
        directory: Path,
        *,
        keep: str,
    ) -> None:

        for entry in directory.iterdir():
            match = _BUILD_FILE_RE.match(entry.name)

            stale = (
                (match is not None and match["build"] != keep)
                or entry.name.endswith(".tmp")
            )

            if stale:
                try:
                    entry.unlink()
                except OSError:
                    logger.warning(
                        "stale_index_file_not_removed",
                        extra={"file": entry.name},
                    )

    # ---- read ----

    def info(self, collection_id: uuid.UUID) -> IndexInfo | None:
        """Describe the live index, or None when there is none (or it cannot be read)."""

        path = self._directory(collection_id) / CURRENT_FILE

        with self.lock(collection_id):
            try:
                return IndexInfo(
                    **json.loads(path.read_text(encoding="utf-8"))
                )

            except FileNotFoundError:
                return None

            except (OSError, ValueError, TypeError):
                logger.warning(
                    "index_pointer_unreadable",
                    exc_info=True,
                )
                return None

    def _load(self, collection_id: uuid.UUID) -> _Loaded | None:

        info = self.info(collection_id)

        if info is None:
            self._cache.pop(collection_id, None)
            return None

        cached = self._cache.get(collection_id)

        if cached is not None and cached.info.build_id == info.build_id:
            self._cache.move_to_end(collection_id)
            return cached

        directory = self._directory(collection_id)

        try:
            index = faiss.read_index(
                str(directory / f"{info.build_id}.faiss")
            )

            raw_ids = json.loads(
                (directory / f"{info.build_id}.ids.json").read_text(
                    encoding="utf-8"
                )
            )

            chunk_ids = [
                uuid.UUID(value)
                for value in raw_ids
            ]

        except Exception:
            logger.error(
                "index_load_failed",
                exc_info=True,
            )
            raise IndexStoreError(
                "The search index is damaged. Rebuild it."
            ) from None

        if not (
            index.ntotal == info.count == len(chunk_ids)
            and index.d == info.dimension
        ):
            raise IndexStoreError(
                "The search index is inconsistent. Rebuild it."
            )

        # NEW: Map each chunk UUID to its FAISS vector position.
        position = {
            chunk_id: i
            for i, chunk_id in enumerate(chunk_ids)
        }

        loaded = _Loaded(
            info=info,
            index=index,
            chunk_ids=chunk_ids,
            position=position,
        )

        self._cache[collection_id] = loaded

        while len(self._cache) > CACHE_SIZE:
            self._cache.popitem(last=False)

        return loaded

    def search(
        self,
        collection_id: uuid.UUID,
        query: np.ndarray,
        *,
        top_k: int,
        allowed_chunk_ids: AbstractSet[uuid.UUID] | None = None,
    ) -> list[SearchHit]:
        """The best chunks for a query vector, highest score first.

        With allowed_chunk_ids only those chunks can be returned
        (fewer than top_k if the collection does not have enough).
        """

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        if allowed_chunk_ids is not None and not allowed_chunk_ids:
            return []

        with self.lock(collection_id):

            loaded = self._load(collection_id)

            if loaded is None or loaded.info.count == 0:
                return []

            vector = np.ascontiguousarray(
                query,
                dtype=np.float32,
            ).reshape(1, -1)

            if vector.shape[1] != loaded.info.dimension:
                raise IndexStoreError(
                    "The query does not match the index's vector size."
                )

            count = loaded.info.count

            if allowed_chunk_ids is None:
                k = min(count, top_k)
            else:
                k = min(
                    count,
                    max(
                        top_k * INITIAL_FILTER_OVERSAMPLE,
                        MIN_FILTER_CANDIDATES,
                    ),
                )

            while True:

                scores, positions = loaded.index.search(vector, k)

                hits: list[SearchHit] = []

                for score, position in zip(
                    scores[0],
                    positions[0],
                    strict=True,
                ):

                    if position < 0:
                        continue

                    chunk_id = loaded.chunk_ids[int(position)]

                    if (
                        allowed_chunk_ids is not None
                        and chunk_id not in allowed_chunk_ids
                    ):
                        continue

                    hits.append(
                        SearchHit(
                            chunk_id=chunk_id,
                            score=float(score),
                        )
                    )

                    if len(hits) == top_k:
                        break

                if len(hits) == top_k or k >= count:
                    return hits

                k = min(
                    count,
                    k * INITIAL_FILTER_OVERSAMPLE,
                )

    # ---- NEW: retrieve cosine scores for selected chunks ----

    def scores_for(
        self,
        collection_id: uuid.UUID,
        query: np.ndarray,
        chunk_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, float]:
        """Cosine score of specific chunks.

        Vectors are L2-normalized, so their dot product equals
        cosine similarity.

        This allows keyword-retrieved chunks to receive semantic
        scores even when they were not returned by FAISS search.
        """

        with self.lock(collection_id):

            loaded = self._load(collection_id)

            if loaded is None:
                return {}

            vector = np.ascontiguousarray(
                query,
                dtype=np.float32,
            ).reshape(-1)

            if vector.shape[0] != loaded.info.dimension:
                raise IndexStoreError(
                    "The query does not match the index's vector size."
                )

            out: dict[uuid.UUID, float] = {}

            for chunk_id in chunk_ids:

                position = loaded.position.get(chunk_id)

                if position is not None:
                    out[chunk_id] = float(
                        np.dot(
                            loaded.index.reconstruct(position),
                            vector,
                        )
                    )

            return out

    # ---- delete ----

    def delete(self, collection_id: uuid.UUID) -> None:
        """Remove the collection's index files (the database vectors are not touched)."""

        with self.lock(collection_id):

            self._cache.pop(collection_id, None)

            # NEW: Remove the corresponding BM25 lexical cache.
            self.lexical.drop(collection_id)

            shutil.rmtree(
                self._directory(collection_id),
                ignore_errors=True,
            )


def _write_json_atomic(path: Path, payload: Any) -> None:
    temporary = path.with_name(
        f"{path.name}.{uuid.uuid4().hex}.tmp"
    )

    try:
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary, path)

    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
