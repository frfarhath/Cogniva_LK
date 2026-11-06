# backend/app/api/routes/stats.py
"""Study dashboard endpoints."""

import uuid

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.study import CollectionStats, DocumentStats
from app.services import stats as stats_service

router = APIRouter(tags=["stats"])


@router.get(
    "/documents/{document_id}/stats",
    response_model=DocumentStats,
    summary="Messages, questions and quiz accuracy of one document",
)
def document_stats(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DocumentStats:
    return stats_service.document_stats(db, user, document_id)


@router.get(
    "/collections/{collection_id}/stats",
    response_model=CollectionStats,
    summary="Dashboard totals of a collection, plus one row per document",
)
def collection_stats(
    collection_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> CollectionStats:
    return stats_service.collection_stats(db, user, collection_id)
