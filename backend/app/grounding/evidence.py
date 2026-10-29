# backend/app/grounding/evidence.py
"""Decide whether retrieval found enough evidence to answer at all."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvidenceAssessment:
    sufficient: bool
    top_score: float | None
    usable_hits: int
    reason: str | None  # None when sufficient; else "no_results" or "low_similarity"


def assess_evidence(
    scores: Sequence[float], *, min_score: float, min_hits: int
) -> EvidenceAssessment:
    """Scores are cosine similarities.

    Enough evidence means at least `min_hits` scores >= `min_score`.
    """
    if not scores:
        return EvidenceAssessment(False, None, 0, "no_results")
    usable = sum(1 for score in scores if score >= min_score)
    top = max(scores)
    if usable < min_hits:
        return EvidenceAssessment(False, top, usable, "low_similarity")
    return EvidenceAssessment(True, top, usable, None)