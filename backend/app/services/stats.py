# backend/app/services/stats.py
"""Study dashboard numbers per document and per collection (StudyMate's /sessions/stats)."""

import uuid

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Document, DocumentStatus, User
from app.repositories import collections as collections_repo
from app.repositories import documents as documents_repo
from app.repositories import stats as stats_repo
from app.schemas.attempt import accuracy
from app.schemas.study import CollectionStats, DocumentStats


def _document_stats(
    document: Document,
    *,
    chunks: int,
    questions: dict[str, int] | None,
    attempts: tuple[int, int, int] | None,
    messages: int,
) -> DocumentStats:
    by_kind = questions or {}
    attempt_count, correct, attempted = attempts or (0, 0, 0)
    return DocumentStats(
        document_id=document.id,
        filename=document.original_filename,
        status=document.status,
        page_count=document.page_count,
        chunk_count=chunks,
        messages=messages,
        questions_total=sum(by_kind.values()),
        mcq_questions=by_kind.get("mcq", 0),
        short_answer_questions=by_kind.get("short_answer", 0),
        attempts=attempt_count,
        correct=correct,
        accuracy=accuracy(correct, attempt_count),
        questions_attempted=attempted,
    )


def document_stats(db: Session, user: User, document_id: uuid.UUID) -> DocumentStats:
    document = documents_repo.get_owned(db, user.id, document_id)
    if document is None:
        raise NotFoundError("Document not found.")
    cid = document.collection_id
    return _document_stats(
        document,
        chunks=stats_repo.chunk_counts(db, cid, document_id=document.id).get(document.id, 0),
        questions=stats_repo.question_counts(db, user.id, cid, document_id=document.id).get(
            document.id
        ),
        attempts=stats_repo.attempt_totals(db, user.id, cid, document_id=document.id).get(
            document.id
        ),
        messages=stats_repo.message_counts(db, user.id, cid, document_id=document.id).get(
            document.id, 0
        ),
    )


def collection_stats(db: Session, user: User, collection_id: uuid.UUID) -> CollectionStats:
    if collections_repo.get_owned(db, user.id, collection_id) is None:
        raise NotFoundError("Collection not found.")
    documents = stats_repo.documents_of(db, collection_id)
    chunks = stats_repo.chunk_counts(db, collection_id)
    questions = stats_repo.question_counts(db, user.id, collection_id)
    attempts = stats_repo.attempt_totals(db, user.id, collection_id)
    messages = stats_repo.message_counts(db, user.id, collection_id)

    per_document = [
        _document_stats(
            document,
            chunks=chunks.get(document.id, 0),
            questions=questions.get(document.id),
            attempts=attempts.get(document.id),
            messages=messages.get(document.id, 0),
        )
        for document in documents
    ]
    attempt_count = sum(item.attempts for item in per_document)
    correct = sum(item.correct for item in per_document)
    return CollectionStats(
        collection_id=collection_id,
        documents=len(per_document),
        ready_documents=sum(1 for d in documents if d.status == DocumentStatus.READY),
        topics=stats_repo.topic_total(db, collection_id),
        messages=sum(item.messages for item in per_document),
        questions_total=sum(item.questions_total for item in per_document),
        attempts=attempt_count,
        correct=correct,
        accuracy=accuracy(correct, attempt_count),
        questions_attempted=sum(item.questions_attempted for item in per_document),
        per_document=per_document,
    )
