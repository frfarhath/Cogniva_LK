# backend/app/services/chat.py
"""Document chat: ask, read history, clear, and edit a question. Everything is owner-scoped.

One document is one conversation (StudyMate's "session"). Answers reuse the grounded answering
service restricted to the document, so every answer is cited and verified. The last few messages
are passed to the model so follow-ups such as "explain that more simply" work, and a very short
follow-up is searched together with the previous question. Earlier turns are context only: the
model is told never to cite them.

A failed model call stores nothing (no orphan question). Editing deletes the edited question and
everything after it only AFTER the new answer exists, so a failure never loses history.
"""

import logging
import re
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.embeddings.base import Embedder
from app.llm.base import LLMClient
from app.models import ChatMessage, Document, User
from app.repositories import chat as chat_repo
from app.repositories import documents as documents_repo
from app.repositories import questions as questions_repo
from app.repositories.questions import USABLE_STATUSES
from app.retrieval.faiss_store import CollectionIndexStore
from app.services import answering as answering_service

logger = logging.getLogger(__name__)

HISTORY_MESSAGES = 6
HISTORY_CHARS = 600
SHORT_FOLLOW_UP_WORDS = 4
_MARKER_RE = re.compile(r"\[\s*S\d+(?:\s*,\s*S\d+)*\s*\]")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([.!?,;:])")


class DocumentNotReadyError(ConflictError):
    code = "document_not_ready"
    default_message = "The document has no usable text yet. Wait until it is ready."


class InvalidChatMessageError(AppError):
    status_code = 400
    code = "invalid_chat_message"
    default_message = "Only your own questions can be edited."


def _require_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    document = documents_repo.get_owned(db, user.id, document_id)
    if document is None:
        raise NotFoundError("Document not found.")
    return document


def _require_usable(document: Document) -> None:
    if document.status not in USABLE_STATUSES:
        raise DocumentNotReadyError()


def _clean(text: str) -> str:
    plain = " ".join(_MARKER_RE.sub(" ", text).split())
    return _SPACE_BEFORE_PUNCT_RE.sub(r"\1", plain)[:HISTORY_CHARS]


def _prompt_history(messages: Sequence[ChatMessage]) -> list[tuple[str, str]]:
    """Earlier turns for the prompt: citations removed, refusals left out."""
    return [
        (message.role, _clean(message.content))
        for message in messages
        if message.content.strip() and message.status != "insufficient_evidence"
    ]


def _search_query(question: str, messages: Sequence[ChatMessage]) -> str | None:
    """A short follow-up is searched together with the previous question."""
    if len(question.split()) > SHORT_FOLLOW_UP_WORDS:
        return None
    previous = next((m.content for m in reversed(messages) if m.role == "user"), None)
    return f"{previous} {question}" if previous else None


def _answer(
    db: Session,
    user: User,
    document: Document,
    *,
    question: str,
    top_k: int,
    topic_id: uuid.UUID | None,
    earlier: Sequence[ChatMessage],
    embedder: Embedder | None,
    index_store: CollectionIndexStore,
    llm: LLMClient | None,
    settings: Settings,
) -> answering_service.AnswerResult:
    return answering_service.answer_question(
        db,
        user,
        document.collection_id,
        question=question,
        top_k=top_k,
        topic_id=topic_id,
        document_id=document.id,
        embedder=embedder,
        index_store=index_store,
        llm=llm,
        settings=settings,
        history=_prompt_history(earlier) or None,
        search_query=_search_query(question, earlier),
    )


def _store_exchange(
    db: Session,
    user: User,
    document: Document,
    *,
    question: str,
    topic_id: uuid.UUID | None,
    result: answering_service.AnswerResult,
) -> tuple[ChatMessage, ChatMessage]:
    now = datetime.now(UTC)
    common = {
        "collection_id": document.collection_id,
        "owner_id": user.id,
        "document_id": document.id,
        "topic_id": topic_id,
    }
    asked = ChatMessage(role="user", content=question, created_at=now, **common)

    verification = None
    if result.citations is not None and result.faithfulness is not None:
        verification = {
            "citations_valid": result.citations.ok,
            "faithful": result.faithfulness.ok,
            "supported_ratio": result.faithfulness.supported_ratio,
        }
    answered = ChatMessage(
        role="assistant",
        content=result.answer if result.answer is not None else (result.message or ""),
        status=result.status,
        note=result.message if result.status == "unverified" else None,
        top_score=result.evidence.top_score,
        sources=[
            {
                "source_id": source_id,
                "chunk_id": str(hit.chunk_id),
                "document_id": str(hit.document_id),
                "document_filename": hit.document_filename,
                "page_number": hit.page_number,
                "score": round(hit.score, 4),
                "content": hit.content,
            }
            for source_id, hit in result.sources
        ],
        verification=verification,
        model_name=(result.model or "")[:100] or None,
        # One millisecond later, so the question always sorts before its answer.
        created_at=now + timedelta(milliseconds=1),
        **common,
    )
    chat_repo.add_pair(db, asked, answered)
    db.commit()
    return asked, answered


def ask(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    *,
    question: str,
    top_k: int,
    topic_id: uuid.UUID | None,
    embedder: Embedder | None,
    index_store: CollectionIndexStore,
    llm: LLMClient | None,
    settings: Settings,
) -> tuple[ChatMessage, ChatMessage]:
    document = _require_document(db, user, document_id)
    _require_usable(document)
    earlier = chat_repo.recent_before(
        db, user.id, document.id, before=None, limit=HISTORY_MESSAGES
    )
    result = _answer(
        db, user, document, question=question, top_k=top_k, topic_id=topic_id,
        earlier=earlier, embedder=embedder, index_store=index_store, llm=llm, settings=settings,
    )
    return _store_exchange(db, user, document, question=question, topic_id=topic_id, result=result)


def edit_message(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    message_id: uuid.UUID,
    *,
    question: str,
    top_k: int,
    topic_id: uuid.UUID | None,
    embedder: Embedder | None,
    index_store: CollectionIndexStore,
    llm: LLMClient | None,
    settings: Settings,
) -> tuple[ChatMessage, ChatMessage]:
    """Replace an earlier question: it and everything after it is removed, then re-asked."""
    document = _require_document(db, user, document_id)
    _require_usable(document)
    original = chat_repo.get_owned(db, user.id, message_id)
    if original is None or original.document_id != document.id:
        raise NotFoundError("Message not found.")
    if original.role != "user":
        raise InvalidChatMessageError()

    cutoff = original.created_at
    earlier = chat_repo.recent_before(
        db, user.id, document.id, before=cutoff, limit=HISTORY_MESSAGES
    )
    result = _answer(
        db, user, document, question=question, top_k=top_k, topic_id=topic_id,
        earlier=earlier, embedder=embedder, index_store=index_store, llm=llm, settings=settings,
    )
    chat_repo.delete_from(db, user.id, document.id, cutoff)
    return _store_exchange(db, user, document, question=question, topic_id=topic_id, result=result)


def list_history(
    db: Session, user: User, document_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[ChatMessage], int]:
    document = _require_document(db, user, document_id)
    return chat_repo.list_for_document(db, user.id, document.id, limit=limit, offset=offset)


def clear_history(db: Session, user: User, document_id: uuid.UUID) -> int:
    document = _require_document(db, user, document_id)
    removed = chat_repo.delete_for_document(db, user.id, document.id)
    db.commit()
    return removed


def ask_practice(
    db: Session, user: User, document_id: uuid.UUID, question_id: uuid.UUID
) -> tuple[ChatMessage, ChatMessage]:
    """Show a practice question in the chat: the question on the user side, the stored answer,
    explanation and source excerpt on the assistant side. No model call, so it is instant and
    the citation is always the question's own source."""
    document = _require_document(db, user, document_id)
    found = questions_repo.get_owned(db, user.id, question_id)
    if found is None or found[0].document_id != document.id:
        raise NotFoundError("Question not found.")
    question, filename = found

    now = datetime.now(UTC)
    common = {
        "collection_id": document.collection_id,
        "owner_id": user.id,
        "document_id": document.id,
        "topic_id": question.topic_id,
    }
    asked = ChatMessage(role="user", content=question.question_text, created_at=now, **common)
    answered = ChatMessage(
        role="assistant",
        content=f"Answer: {question.answer_text} [S1]\n{question.explanation} [S1]",
        status="answered",
        sources=[
            {
                "source_id": "S1",
                "chunk_id": str(question.chunk_id) if question.chunk_id else None,
                "document_id": str(question.document_id),
                "document_filename": filename,
                "page_number": question.page_number,
                "score": None,
                "content": question.source_excerpt,
            }
        ],
        # The answer and explanation were checked against this excerpt when the question was made.
        verification={"citations_valid": True, "faithful": True, "supported_ratio": 1.0},
        created_at=now + timedelta(milliseconds=1),
        **common,
    )
    chat_repo.add_pair(db, asked, answered)
    db.commit()
    return asked, answered