
"""Retrieval rules: keep each collection's FAISS index in step with the database,
and search it using dense or hybrid retrieval.

The database holds the vectors (source of truth). The FAISS index is derived
data and is rebuilt from them, so an index can always be recreated.

Hybrid retrieval combines:
- Dense retrieval: FAISS vector similarity.
- Lexical retrieval: BM25 keyword matching.
- Reciprocal Rank Fusion (RRF): combines both ranked result lists.

Search results are re-read from the database, so a hit for a chunk that
no longer exists is silently dropped.
"""

import logging
import uuid
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from app.core.errors import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.embeddings.base import Embedder, EmbeddingError
from app.models import User
from app.repositories import collections as collections_repo
from app.repositories import documents as documents_repo
from app.repositories import embeddings as embeddings_repo
from app.repositories import scope as scope_repo
from app.repositories import topics as topics_repo
from app.retrieval.bm25 import Bm25Index
from app.retrieval.faiss_store import (
    CollectionIndexStore,
    IndexStoreError,
)

logger = logging.getLogger(__name__)

REINDEX_BATCH = 128

# Hybrid retrieval configuration.
HYBRID_CANDIDATES = 30
RRF_K = 60


class RetrievalNotConfiguredError(ServiceUnavailableError):
    code = "retrieval_not_configured"
    default_message = "Search is not configured. Set EMBEDDING_MODEL on the server."


class EmbeddingUnavailableError(ServiceUnavailableError):
    code = "embedding_unavailable"
    default_message = "The embedding model is not available right now."


class IndexUnavailableError(ServiceUnavailableError):
    code = "index_unavailable"
    default_message = (
        "The search index is damaged or missing pieces. Reindex the collection."
    )


class IndexModelMismatchError(ConflictError):
    code = "index_model_mismatch"
    default_message = (
        "The search index was built with a different embedding model. "
        "Reindex the collection."
    )


@dataclass(frozen=True, slots=True)
class SearchResult:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_filename: str
    page_number: int
    chunk_index: int
    score: float
    content: str
    lexical: bool = False


@dataclass(frozen=True, slots=True)
class ReindexResult:
    embedded_chunks: int
    indexed_chunks: int
    model_name: str


@dataclass(frozen=True, slots=True)
class IndexStatus:
    configured: bool
    model_name: str | None
    total_chunks: int
    embedded_chunks: int
    indexed_chunks: int
    built_at: str | None
    up_to_date: bool


def require_embedder(embedder: Embedder | None) -> Embedder:
    if embedder is None:
        raise RetrievalNotConfiguredError()

    return embedder


def _require_collection(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
) -> None:
    if collections_repo.get_owned(db, user.id, collection_id) is None:
        raise NotFoundError("Collection not found.")


# ---- Hybrid retrieval helpers ----


def _build_lexical(
    db: Session,
    collection_id: uuid.UUID,
) -> Bm25Index:
    """Build a BM25 index using the collection's stored chunk text."""

    ids, texts = embeddings_repo.chunk_texts(db, collection_id)

    return Bm25Index(ids, texts)


def _fuse(*rankings: list[uuid.UUID]) -> list[uuid.UUID]:
    """Combine ranked lists using Reciprocal Rank Fusion.

    RRF score = sum(1 / (RRF_K + rank)) across all rankings.

    A chunk appearing near the top of multiple rankings receives
    a higher combined score.
    """

    scores: defaultdict[uuid.UUID, float] = defaultdict(float)

    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] += 1.0 / (RRF_K + rank)

    return sorted(
        scores,
        key=lambda cid: -scores[cid],
    )


# ---- Index lifecycle ----


def rebuild_index(
    db: Session,
    index_store: CollectionIndexStore,
    embedder: Embedder,
    collection_id: uuid.UUID,
) -> int:
    """Rebuild the collection's index from the stored vectors.

    Returns the vector count.

    The read happens inside the collection lock, so two workers that
    finish at the same time each build from everything committed so far
    and the last build is complete.
    """

    model_name = embedder.model_name
    dimension = embedder.dimension

    with index_store.lock(collection_id):

        chunk_ids, matrix = embeddings_repo.index_vectors(
            db,
            collection_id,
            model_name,
            dimension,
        )

        if not chunk_ids:
            index_store.delete(collection_id)
            return 0

        index_store.build(
            collection_id,
            chunk_ids,
            matrix,
            model_name=model_name,
        )

    return len(chunk_ids)


def refresh_index_best_effort(
    db: Session,
    index_store: CollectionIndexStore,
    embedder: Embedder | None,
    collection_id: uuid.UUID,
) -> None:
    """Rebuild after a delete.

    A failure is logged: the database is already correct and search
    drops hits whose chunks no longer exist.
    """

    if embedder is None:
        return

    try:
        rebuild_index(
            db,
            index_store,
            embedder,
            collection_id,
        )

    except Exception:
        logger.error(
            "index_rebuild_failed",
            extra={"collection_id": str(collection_id)},
            exc_info=True,
        )


def reindex_collection(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    *,
    embedder: Embedder | None,
    index_store: CollectionIndexStore,
) -> ReindexResult:
    """Embed every chunk that lacks a vector from the current model,
    then rebuild the index.
    """

    _require_collection(db, user, collection_id)

    embedder = require_embedder(embedder)

    model_name = embedder.model_name

    try:
        dimension = embedder.dimension

    except EmbeddingError:
        raise EmbeddingUnavailableError() from None

    embedded = 0

    while True:

        rows = embeddings_repo.chunks_needing_embedding(
            db,
            collection_id,
            model_name,
            dimension,
            limit=REINDEX_BATCH,
        )

        if not rows:
            break

        chunk_ids = [
            chunk_id
            for chunk_id, _ in rows
        ]

        try:
            vectors = embedder.embed_passages(
                [content for _, content in rows]
            )

        except EmbeddingError:
            raise EmbeddingUnavailableError() from None

        if vectors.shape != (len(chunk_ids), dimension):
            raise EmbeddingUnavailableError()

        embeddings_repo.replace_embeddings(
            db,
            chunk_ids,
            vectors,
            model_name=model_name,
        )

        db.commit()

        embedded += len(chunk_ids)

    indexed = rebuild_index(
        db,
        index_store,
        embedder,
        collection_id,
    )

    return ReindexResult(
        embedded_chunks=embedded,
        indexed_chunks=indexed,
        model_name=model_name,
    )


def index_status(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    *,
    embedder: Embedder | None,
    index_store: CollectionIndexStore,
) -> IndexStatus:
    """Return the embedding and FAISS index status of a collection."""

    _require_collection(db, user, collection_id)

    total = embeddings_repo.chunk_total(
        db,
        collection_id,
    )

    if embedder is None:
        return IndexStatus(
            False,
            None,
            total,
            0,
            0,
            None,
            False,
        )

    model_name = embedder.model_name

    embedded = embeddings_repo.embedded_total(
        db,
        collection_id,
        model_name,
    )

    info = index_store.info(collection_id)

    indexed = (
        info.count
        if info is not None and info.model_name == model_name
        else 0
    )

    built_at = info.built_at if info is not None else None

    up_to_date = (
        embedded == total
        and indexed == embedded
    )

    return IndexStatus(
        True,
        model_name,
        total,
        embedded,
        indexed,
        built_at,
        up_to_date,
    )


# ---- Search ----


def search(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    *,
    query: str,
    top_k: int,
    topic_id: uuid.UUID | None,
    min_score: float | None,
    embedder: Embedder | None,
    index_store: CollectionIndexStore,
    document_id: uuid.UUID | None = None,
    mode: Literal["dense", "hybrid"] = "hybrid",
) -> list[SearchResult]:
    """Retrieve the best chunks of one collection.

    Dense mode:
        Uses FAISS semantic similarity only.

    Hybrid mode:
        Uses FAISS + BM25 + Reciprocal Rank Fusion.

    Optionally limited to one topic and/or one document.
    Both limits apply together.
    """

    _require_collection(
        db,
        user,
        collection_id,
    )

    embedder = require_embedder(embedder)

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    if mode not in ("dense", "hybrid"):
        raise ValueError("mode must be 'dense' or 'hybrid'.")

    # ---- Build access filters ----

    allowed = None

    if topic_id is not None:

        topic = topics_repo.get_owned(
            db,
            user.id,
            topic_id,
        )

        if topic is None or topic.collection_id != collection_id:
            raise NotFoundError("Topic not found.")

        allowed = embeddings_repo.topic_chunk_ids(
            db,
            topic_id,
        )

    if document_id is not None:

        document = documents_repo.get_owned(
            db,
            user.id,
            document_id,
        )

        if document is None or document.collection_id != collection_id:
            raise NotFoundError("Document not found.")

        in_document = scope_repo.document_chunk_ids(
            db,
            document_id,
        )

        allowed = (
            in_document
            if allowed is None
            else allowed & in_document
        )

    # ---- Check FAISS index ----

    info = index_store.info(collection_id)

    if info is None:
        return []

    if info.model_name != embedder.model_name:
        raise IndexModelMismatchError()

    # ---- Generate query embedding ----

    try:
        vector = embedder.embed_query(query)

    except EmbeddingError:
        raise EmbeddingUnavailableError() from None

    if vector.shape[0] != info.dimension:
        raise IndexModelMismatchError()

    # ---- Dense retrieval ----

    hybrid = mode == "hybrid"

    pool = (
        max(top_k, HYBRID_CANDIDATES)
        if hybrid
        else top_k
    )

    try:
        hits = index_store.search(
            collection_id,
            vector,
            top_k=pool,
            allowed_chunk_ids=allowed,
        )

    except IndexStoreError:
        raise IndexUnavailableError() from None

    # Keep the cosine similarity scores from FAISS.
    scores = {
        hit.chunk_id: hit.score
        for hit in hits
    }

    lexical_ids: set[uuid.UUID] = set()

    # ---- Hybrid retrieval ----

    if hybrid:

        # Retrieve the cached BM25 index or build it if necessary.
        lexical = index_store.lexical.get(
            collection_id,
            info.build_id,
            lambda: _build_lexical(db, collection_id),
        )

        # Retrieve keyword matches.
        lexical_hits = lexical.search(
            query,
            top_k=HYBRID_CANDIDATES,
            allowed=allowed,
        )

        lexical_ids = {
            hit.chunk_id
            for hit in lexical_hits
        }

        # Combine FAISS and BM25 rankings using RRF.
        ranking = _fuse(
            [hit.chunk_id for hit in hits],
            [hit.chunk_id for hit in lexical_hits],
        )[:top_k]

        # Some BM25 matches may not have appeared in FAISS results.
        # Obtain their cosine similarity scores directly from FAISS.
        missing = [
            chunk_id
            for chunk_id in ranking
            if chunk_id not in scores
        ]

        if missing:

            try:
                scores.update(
                    index_store.scores_for(
                        collection_id,
                        vector,
                        missing,
                    )
                )

            except IndexStoreError:
                raise IndexUnavailableError() from None

    else:
        # Dense-only retrieval.
        ranking = [
            hit.chunk_id
            for hit in hits
        ][:top_k]

    # ---- Fetch actual chunk details from database ----

    details = embeddings_repo.chunk_details(
        db,
        collection_id,
        ranking,
    )

    results: list[SearchResult] = []

    for chunk_id in ranking:

        row = details.get(chunk_id)

        score = scores.get(chunk_id, 0.0)

        if row is None:
            continue

        if min_score is not None and score < min_score:
            continue

        results.append(
            SearchResult(
                chunk_id=row.chunk_id,
                document_id=row.document_id,
                document_filename=row.document_filename,
                page_number=row.page_number,
                chunk_index=row.chunk_index,
                score=score,
                content=row.content,
                lexical=chunk_id in lexical_ids,
            )
        )

    logger.info(
        "search_completed",
        extra={
            "collection_id": str(collection_id),
            "query_chars": len(query),
            "hits": len(results),
            "mode": mode,
        },
    )

    return results
