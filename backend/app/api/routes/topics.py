# backend/app/api/routes/topics.py
"""Topic endpoints. Route handlers stay thin; rules live in the service layer."""

import uuid

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession, PaginationDep
from app.schemas.common import Page
from app.schemas.topic import (
    DocumentTopic,
    RefreshResponse,
    TopicMerge,
    TopicRename,
    TopicSource,
    TopicSummary,
    to_topic_summary,
)
from app.services import topics as topics_service

router = APIRouter(tags=["topics"])


@router.get(
    "/collections/{collection_id}/topics",
    response_model=Page[TopicSummary],
    summary="List a collection's topics",
)
def list_topics(
    collection_id: uuid.UUID, user: CurrentUser, db: DbSession, pagination: PaginationDep
) -> Page[TopicSummary]:
    rows, total = topics_service.list_topics(
        db, user, collection_id, limit=pagination.limit, offset=pagination.offset
    )
    return Page[TopicSummary](
        items=[to_topic_summary(*row) for row in rows],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "/collections/{collection_id}/topics/refresh",
    response_model=RefreshResponse,
    summary="Recompute topics from the stored document sections",
)
def refresh_topics(
    collection_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> RefreshResponse:
    result = topics_service.refresh_for_user(db, user, collection_id)
    return RefreshResponse(created=result.created, removed=result.removed, total=result.total)


@router.get("/topics/{topic_id}", response_model=TopicSummary, summary="Get a topic")
def get_topic(topic_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TopicSummary:
    return to_topic_summary(*topics_service.get_topic(db, user, topic_id))


@router.get(
    "/topics/{topic_id}/sources",
    response_model=Page[TopicSource],
    summary="Where a topic appears: documents, section titles and page ranges",
)
def list_topic_sources(
    topic_id: uuid.UUID, user: CurrentUser, db: DbSession, pagination: PaginationDep
) -> Page[TopicSource]:
    rows, total = topics_service.list_sources(
        db, user, topic_id, limit=pagination.limit, offset=pagination.offset
    )
    return Page[TopicSource](
        items=[
            TopicSource(
                document_id=row.document_id,
                document_filename=row.document_filename,
                section_title=row.section_title,
                level=row.level,
                start_page=row.start_page,
                end_page=row.end_page,
                method=row.method,
            )
            for row in rows
        ],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.patch(
    "/topics/{topic_id}",
    response_model=TopicSummary,
    summary="Rename a topic",
    responses={
        409: {"description": "Another topic already uses this name"},
        422: {"description": "The name has no letters or digits"},
    },
)
def rename_topic(
    topic_id: uuid.UUID, payload: TopicRename, user: CurrentUser, db: DbSession
) -> TopicSummary:
    return to_topic_summary(*topics_service.rename_topic(db, user, topic_id, payload.name))


@router.post(
    "/topics/{topic_id}/merge",
    response_model=TopicSummary,
    summary="Merge this topic into another topic of the same collection",
    responses={400: {"description": "Same topic, or topics from different collections"}},
)
def merge_topic(
    topic_id: uuid.UUID, payload: TopicMerge, user: CurrentUser, db: DbSession
) -> TopicSummary:
    return to_topic_summary(*topics_service.merge_topics(db, user, topic_id, payload.target_id))


@router.get(
    "/documents/{document_id}/topics",
    response_model=list[DocumentTopic],
    summary="The topics found in one document, with page ranges",
)
def list_document_topics(
    document_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[DocumentTopic]:
    return [
        DocumentTopic(
            topic_id=row.topic_id,
            topic_name=row.topic_name,
            section_title=row.section_title,
            level=row.level,
            start_page=row.start_page,
            end_page=row.end_page,
        )
        for row in topics_service.document_topics(db, user, document_id)
    ]