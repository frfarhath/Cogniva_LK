# backend/app/api/routes/answers.py
import uuid

from fastapi import APIRouter, Request

from app.api.dependencies import (
    CurrentUser,
    DbSession,
    EmbedderDep,
    IndexStoreDep,
    LLMDep,
    SettingsDep,
)
from app.schemas.answer import (
    AnswerRequest,
    AnswerResponse,
    AnswerSource,
    EvidenceInfo,
    UnsupportedSentence,
    VerificationInfo,
)
from app.services import answering as answering_service

router = APIRouter(tags=["answers"])


@router.post(
    "/collections/{collection_id}/answer",
    response_model=AnswerResponse,
    summary="Answer a question from the collection's documents, with verified citations",
    responses={
        404: {"description": "Collection, topic or document not found"},
        429: {"description": "The language model is rate limited"},
        503: {
            "description": "Answering or search is not configured, or the model is unavailable"
        },
        504: {"description": "The language model timed out"},
    },
)
def answer_question(
    collection_id: uuid.UUID,
    payload: AnswerRequest,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    embedder: EmbedderDep,
    index_store: IndexStoreDep,
    llm: LLMDep,
    settings: SettingsDep,
) -> AnswerResponse:
    # Apply the per-user limit before embedding or LLM configuration checks.
    request.app.state.llm_rate_limiter.check(
        str(user.id),
        settings.llm_rate_limit_per_minute,
    )

    result = answering_service.answer_question(
        db,
        user,
        collection_id,
        question=payload.question,
        top_k=payload.top_k,
        topic_id=payload.topic_id,
        document_id=payload.document_id,
        embedder=embedder,
        index_store=index_store,
        llm=llm,
        settings=settings,
    )

    verification = None
    if result.citations is not None and result.faithfulness is not None:
        verification = VerificationInfo(
            citations_valid=result.citations.ok,
            cited_source_ids=list(result.citations.cited_ids),
            invalid_citations=list(result.citations.invalid_ids),
            uncited_sentences=list(result.citations.uncited_sentences),
            quotes_not_found=list(result.citations.quotes_not_found),
            faithful=result.faithfulness.ok,
            supported_ratio=result.faithfulness.supported_ratio,
            unsupported_sentences=[
                UnsupportedSentence(sentence=s.sentence, support=s.support)
                for s in result.faithfulness.unsupported
            ],
        )

    return AnswerResponse(
        status=result.status,  # type: ignore[arg-type]
        answer=result.answer,
        message=result.message,
        model=result.model,
        sources=[
            AnswerSource(
                source_id=source_id,
                chunk_id=hit.chunk_id,
                document_id=hit.document_id,
                document_filename=hit.document_filename,
                page_number=hit.page_number,
                score=hit.score,
                content=hit.content,
            )
            for source_id, hit in result.sources
        ],
        evidence=EvidenceInfo(
            sufficient=result.evidence.sufficient,
            top_score=result.evidence.top_score,
            usable_hits=result.evidence.usable_hits,
            reason=result.evidence.reason,
        ),
        verification=verification,
    )
