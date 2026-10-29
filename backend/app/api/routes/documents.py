# backend/app/api/routes/documents.py
"""Document endpoints: upload, inspect, reprocess, delete."""

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Query, Response, UploadFile

from app.api.dependencies import (
    CurrentUser,
    DbSession,
    EmbedderDep,
    IndexStoreDep,
    PaginationDep,
    RunnerDep,
    SettingsDep,
    StorageDep,
)
from app.models import DocumentStatus
from app.schemas.common import Page
from app.schemas.document import (
    ChunkResponse,
    DocumentDetail,
    DocumentStatusResponse,
    DocumentSummary,
    UploadResponse,
    UploadResult,
    to_chunk,
    to_detail,
    to_status,
    to_summary,
)
from app.services import documents as documents_service

router = APIRouter(tags=["documents"])


@router.post(
    "/collections/{collection_id}/documents",
    response_model=UploadResponse,
    status_code=202,
    summary="Upload one or more PDFs",
    description=(
        "Each file is validated independently, so one bad file never blocks the others. "
        "Returns 202 when at least one file was accepted for processing, otherwise 200. "
        "Check each entry in `results`. Poll `GET /documents/{id}/status` for progress."
    ),
    responses={
        413: {"description": "Too many files or the request is too large"},
        411: {"description": "Content-Length header missing"},
    },
)
def upload_documents(
    collection_id: uuid.UUID,
    response: Response,
    files: Annotated[list[UploadFile], File(description="One or more PDF files.")],
    user: CurrentUser,
    db: DbSession,
    storage: StorageDep,
    runner: RunnerDep,
    settings: SettingsDep,
) -> UploadResponse:
    outcomes = documents_service.upload_documents(
        db, user, collection_id, list(files), storage=storage, runner=runner, settings=settings
    )
    accepted = sum(1 for o in outcomes if o.outcome == "accepted")
    if accepted == 0:
        response.status_code = 200
    return UploadResponse(
        accepted=accepted,
        duplicates=sum(1 for o in outcomes if o.outcome == "duplicate"),
        rejected=sum(1 for o in outcomes if o.outcome == "rejected"),
        results=[
            UploadResult(
                filename=o.filename,
                outcome=o.outcome,
                document_id=o.document_id,
                error_code=o.error_code,
                message=o.message,
            )
            for o in outcomes
        ],
    )


@router.get(
    "/collections/{collection_id}/documents",
    response_model=Page[DocumentSummary],
    summary="List a collection's documents",
)
def list_documents(
    collection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    pagination: PaginationDep,
    status_filter: Annotated[
        DocumentStatus | None, Query(alias="status", description="Only documents in this state.")
    ] = None,
) -> Page[DocumentSummary]:
    documents, total = documents_service.list_documents(
        db,
        user,
        collection_id,
        status=status_filter,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return Page[DocumentSummary](
        items=[to_summary(document) for document in documents],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get("/documents/{document_id}", response_model=DocumentDetail, summary="Get a document")
def get_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DocumentDetail:
    document, chunk_count = documents_service.get_document(db, user, document_id)
    return to_detail(document, chunk_count)


@router.get(
    "/documents/{document_id}/status",
    response_model=DocumentStatusResponse,
    summary="Get a document's processing status",
)
def get_document_status(
    document_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> DocumentStatusResponse:
    document, chunk_count = documents_service.get_document(db, user, document_id)
    return to_status(document, chunk_count)


@router.get(
    "/documents/{document_id}/chunks",
    response_model=Page[ChunkResponse],
    summary="Inspect extracted chunks and their source pages",
)
def list_document_chunks(
    document_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    pagination: PaginationDep,
    page_number: Annotated[int | None, Query(ge=1, description="Only this PDF page.")] = None,
) -> Page[ChunkResponse]:
    chunks, total = documents_service.list_chunks(
        db,
        user,
        document_id,
        page_number=page_number,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return Page[ChunkResponse](
        items=[to_chunk(chunk) for chunk in chunks],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "/documents/{document_id}/reprocess",
    response_model=DocumentStatusResponse,
    status_code=202,
    summary="Process a document again",
    responses={409: {"description": "Still processing, or the stored file is missing"}},
)
def reprocess_document(
    document_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    storage: StorageDep,
    runner: RunnerDep,
) -> DocumentStatusResponse:
    document = documents_service.reprocess_document(
        db, user, document_id, storage=storage, runner=runner
    )
    _, chunk_count = documents_service.get_document(db, user, document.id)
    return to_status(document, chunk_count)

@router.delete("/documents/{document_id}", status_code=204, summary="Delete a document")
def delete_document(
    document_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    storage: StorageDep,
    index_store: IndexStoreDep,
    embedder: EmbedderDep,
) -> Response:
    documents_service.delete_document(
        db, user, document_id, storage=storage, index_store=index_store, embedder=embedder
    )
    return Response(status_code=204)