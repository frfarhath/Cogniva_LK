# backend/app/api/routes/search.py
"""Search endpoints. Route handlers stay thin; rules live in the service layer."""

import uuid
from datetime import datetime

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession, EmbedderDep, IndexStoreDep
from app.schemas.search import (
    IndexStatusResponse,
    ReindexResponse,
    SearchRequest,
    SearchResponse,
    SearchResultItem,
)
from app.services import retrieval as retrieval_service

router = APIRouter(tags=["retrieval"])


@router.post(
    "/collections/{collection_id}/search",
    response_model=SearchResponse,
    summary="Find the passages of a collection that best match a question",
    responses={
        404: {"description": "Collection or topic not found"},
        409: {"description": "The index was built with another model; reindex"},
        503: {"description": "Search is not configured or the model is unavailable"},
    },
)
def search_collection(
    collection_id: uuid.UUID,
    payload: SearchRequest,
    user: CurrentUser,
    db: DbSession,
    embedder: EmbedderDep,
    index_store: IndexStoreDep,
) -> SearchResponse:
    results = retrieval_service.search(
        db,
        user,
        collection_id,
        query=payload.query,
        top_k=payload.top_k,
        topic_id=payload.topic_id,
        min_score=payload.min_score,
        embedder=embedder,
        index_store=index_store,
    )
    return SearchResponse(
        query=payload.query,
        topic_id=payload.topic_id,
        results=[
            SearchResultItem(
                chunk_id=r.chunk_id,
                document_id=r.document_id,
                document_filename=r.document_filename,
                page_number=r.page_number,
                chunk_index=r.chunk_index,
                score=r.score,
                content=r.content,
            )
            for r in results
        ],
    )


@router.post(
    "/collections/{collection_id}/reindex",
    response_model=ReindexResponse,
    summary="Embed missing chunks and rebuild the collection's search index",
    description=(
        "Use after changing EMBEDDING_MODEL or when the index is reported damaged. "
        "Runs synchronously, so large collections take a while."
    ),
)
def reindex_collection(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    embedder: EmbedderDep,
    index_store: IndexStoreDep,
) -> ReindexResponse:
    result = retrieval_service.reindex_collection(
        db, user, collection_id, embedder=embedder, index_store=index_store
    )
    return ReindexResponse(
        model_name=result.model_name,
        embedded_chunks=result.embedded_chunks,
        indexed_chunks=result.indexed_chunks,
    )


@router.get(
    "/collections/{collection_id}/index",
    response_model=IndexStatusResponse,
    summary="How complete the collection's search index is",
)
def get_index_status(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    embedder: EmbedderDep,
    index_store: IndexStoreDep,
) -> IndexStatusResponse:
    status = retrieval_service.index_status(
        db, user, collection_id, embedder=embedder, index_store=index_store
    )
    return IndexStatusResponse(
        configured=status.configured,
        model_name=status.model_name,
        total_chunks=status.total_chunks,
        embedded_chunks=status.embedded_chunks,
        indexed_chunks=status.indexed_chunks,
        built_at=datetime.fromisoformat(status.built_at) if status.built_at else None,
        up_to_date=status.up_to_date,
    )