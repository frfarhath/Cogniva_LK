# backend/app/api/routes/collections.py
"""Collection endpoints. Route handlers stay thin; rules live in the service layer."""

import uuid

from fastapi import APIRouter, Response

from app.api.dependencies import CurrentUser, DbSession, IndexStoreDep, PaginationDep, StorageDep
from app.models import Collection
from app.schemas.collection import CollectionCreate, CollectionResponse, CollectionUpdate
from app.schemas.common import Page
from app.services import collections as collections_service

router = APIRouter(prefix="/collections", tags=["collections"])


def _response(collection: Collection, document_count: int) -> CollectionResponse:
    return CollectionResponse(
        id=collection.id,
        name=collection.name,
        description=collection.description,
        document_count=document_count,
        created_at=collection.created_at,
        updated_at=collection.updated_at,
    )


@router.post(
    "",
    response_model=CollectionResponse,
    status_code=201,
    summary="Create a collection",
    responses={409: {"description": "You already have a collection with this name"}},
)
def create_collection(
    payload: CollectionCreate, user: CurrentUser, db: DbSession
) -> CollectionResponse:
    collection, count = collections_service.create_collection(
        db, user, name=payload.name, description=payload.description
    )
    return _response(collection, count)


@router.get("", response_model=Page[CollectionResponse], summary="List your collections")
def list_collections(
    user: CurrentUser, db: DbSession, pagination: PaginationDep
) -> Page[CollectionResponse]:
    rows, total = collections_service.list_collections(
        db, user, limit=pagination.limit, offset=pagination.offset
    )
    return Page[CollectionResponse](
        items=[_response(collection, count) for collection, count in rows],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get("/{collection_id}", response_model=CollectionResponse, summary="Get a collection")
def get_collection(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> CollectionResponse:
    collection, count = collections_service.get_collection(db, user, collection_id)
    return _response(collection, count)


@router.patch(
    "/{collection_id}",
    response_model=CollectionResponse,
    summary="Rename a collection or change its description",
)
def update_collection(
    collection_id: uuid.UUID, payload: CollectionUpdate, user: CurrentUser, db: DbSession
) -> CollectionResponse:
    collection, count = collections_service.update_collection(
        db, user, collection_id, payload.model_dump(exclude_unset=True)
    )
    return _response(collection, count)


@router.delete(
    "/{collection_id}",
    status_code=204,
    summary="Delete a collection and all its documents",
)
def delete_collection(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    storage: StorageDep,
    index_store: IndexStoreDep,
) -> Response:
    collections_service.delete_collection(
        db, user, collection_id, storage=storage, index_store=index_store
    )
    return Response(status_code=204)