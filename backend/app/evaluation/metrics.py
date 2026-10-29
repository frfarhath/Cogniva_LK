# backend/app/evaluation/metrics.py
"""Retrieval metrics for ranked pages with binary relevance.

Items are compared by identity, here (document_id, page_number), so the labels survive changes to
chunk size. Duplicates in a ranking are collapsed to their first position.
"""

import math
from collections.abc import Hashable, Sequence, Set


def compute_metrics(
    ranked: Sequence[Hashable], relevant: Set[Hashable], ks: Sequence[int]
) -> dict[str, float]:
    ranking = list(dict.fromkeys(ranked))
    first = next((rank for rank, item in enumerate(ranking, 1) if item in relevant), None)
    metrics: dict[str, float] = {"mrr": 1.0 / first if first else 0.0}
    for k in ks:
        top = ranking[:k]
        hits = sum(1 for item in top if item in relevant)
        dcg = sum(1 / math.log2(rank + 1) for rank, item in enumerate(top, 1) if item in relevant)
        ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(len(relevant), k) + 1))
        metrics[f"hit@{k}"] = 1.0 if hits else 0.0
        metrics[f"recall@{k}"] = hits / len(relevant) if relevant else 0.0
        metrics[f"precision@{k}"] = hits / len(top) if top else 0.0
        metrics[f"ndcg@{k}"] = dcg / ideal if ideal else 0.0
    return metrics


def mean_metrics(per_case: Sequence[dict[str, float]]) -> dict[str, float]:
    if not per_case:
        return {}
    return {key: sum(case[key] for case in per_case) / len(per_case) for key in per_case[0]}