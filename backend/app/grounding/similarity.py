# backend/app/grounding/similarity.py
"""Near-duplicate detection for generated questions (ported from StudyMate's DedupEngine).

Two questions are near-duplicates when a blend of word overlap (Jaccard) and 3-word-phrase
overlap reaches SIMILARITY_THRESHOLD. Unlike the old in-memory engine, the history comes from the
database, so it survives restarts and works across several server processes. Pure functions.
"""

from collections.abc import Iterable, Sequence

from app.grounding.text import word_tokens

SIMILARITY_THRESHOLD = 0.55
NGRAM_SIZE = 3
WORD_WEIGHT = 0.6
NGRAM_WEIGHT = 0.4


def _ngrams(words: Sequence[str], size: int = NGRAM_SIZE) -> set[tuple[str, ...]]:
    if len(words) < size:
        return {tuple(words)}
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


def similarity(first: str, second: str) -> float:
    """0.0 (nothing shared) to 1.0 (same words in the same order)."""
    words_a, words_b = word_tokens(first), word_tokens(second)
    set_a, set_b = set(words_a), set(words_b)
    union = set_a | set_b
    word_sim = len(set_a & set_b) / len(union) if union else 0.0

    grams_a, grams_b = _ngrams(words_a), _ngrams(words_b)
    gram_union = grams_a | grams_b
    gram_sim = len(grams_a & grams_b) / len(gram_union) if gram_union else 0.0
    return WORD_WEIGHT * word_sim + NGRAM_WEIGHT * gram_sim


def is_near_duplicate(
    candidate: str, existing: Iterable[str], threshold: float = SIMILARITY_THRESHOLD
) -> bool:
    return any(similarity(candidate, item) >= threshold for item in existing)
