# backend/app/services/evaluation.py
"""Run labelled queries through search and score the rankings."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.embeddings.base import Embedder
from app.evaluation.metrics import compute_metrics, mean_metrics
from app.models import User
from app.retrieval.faiss_store import CollectionIndexStore
from app.services import retrieval as retrieval_service

Page = tuple[uuid.UUID, int]  # (document_id, page_number)


@dataclass(frozen=True, slots=True)
class EvalCase:
    query: str
    relevant: frozenset[Page]
    topic_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class CaseResult:
    query: str
    retrieved: list[Page]
    metrics: dict[str, float]


def evaluate_retrieval(
    db: Session,
    user: User,
    collection_id: uuid.UUID,
    *,
    cases: Sequence[EvalCase],
    ks: Sequence[int],
    embedder: Embedder | None,
    index_store: CollectionIndexStore,
) -> tuple[list[CaseResult], dict[str, float]]:
    ks = sorted(set(ks))
    results: list[CaseResult] = []
    for case in cases:
        hits = retrieval_service.search(
            db,
            user,
            collection_id,
            query=case.query,
            top_k=ks[-1],
            topic_id=case.topic_id,
            min_score=None,
            embedder=embedder,
            index_store=index_store,
        )
        retrieved = list(dict.fromkeys((hit.document_id, hit.page_number) for hit in hits))
        results.append(CaseResult(
            case.query, 
            retrieved, 
            compute_metrics(
                retrieved, 
                case.relevant, ks)))
    return results, mean_metrics([result.metrics for result in results])