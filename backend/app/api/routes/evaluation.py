# backend/app/api/routes/evaluation.py
import uuid

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession, EmbedderDep, IndexStoreDep
from app.schemas.evaluation import (
    CaseMetrics,
    RelevantPage,
    RetrievalEvalRequest,
    RetrievalEvalResponse,
)
from app.services import evaluation as evaluation_service

router = APIRouter(tags=["evaluation"])


@router.post(
    "/collections/{collection_id}/evaluation/retrieval",
    response_model=RetrievalEvalResponse,
    summary="Score search quality against labelled queries",
    description=(
        "Each case lists the pages (document_id + page_number) that should be found for a query. "
        "Returns hit@k, recall@k, precision@k, ndcg@k and MRR per case and averaged."
    ),
)
def evaluate_retrieval(
    collection_id: uuid.UUID,
    payload: RetrievalEvalRequest,
    user: CurrentUser,
    db: DbSession,
    embedder: EmbedderDep,
    index_store: IndexStoreDep,
) -> RetrievalEvalResponse:
    cases = [
        evaluation_service.EvalCase(
            query=case.query,
            relevant=frozenset((page.document_id, page.page_number) for page in case.relevant),
            topic_id=case.topic_id,
        )
        for case in payload.cases
    ]
    results, aggregate = evaluation_service.evaluate_retrieval(
        db, user, collection_id, cases=cases, ks=payload.ks,
        embedder=embedder, index_store=index_store,
    )
    return RetrievalEvalResponse(
        ks=sorted(set(payload.ks)),
        cases=[
            CaseMetrics(
                query=result.query,
                retrieved=[RelevantPage(document_id=d, page_number=p) for d, p in result.retrieved],
                metrics=result.metrics,
            )
            for result in results
        ],
        aggregate=aggregate,
    )