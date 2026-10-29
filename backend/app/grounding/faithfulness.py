# backend/app/grounding/faithfulness.py
"""A cheap, deterministic faithfulness check: is each sentence's wording found in its sources?

Support = the share of a sentence's content words that occur in the sources it cites (or in all
sources when it cites none). This catches invented facts and off-topic sentences. It does NOT
understand meaning, so a sentence that reuses source words in a false way can pass. Treat it as a
guard, not a proof.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.grounding.text import Sentence, content_tokens

MIN_CONTENT_WORDS = 3


@dataclass(frozen=True, slots=True)
class SentenceSupport:
    sentence: str
    support: float


@dataclass(frozen=True, slots=True)
class FaithfulnessReport:
    checked: int
    unsupported: tuple[SentenceSupport, ...]
    supported_ratio: float

    @property
    def ok(self) -> bool:
        return not self.unsupported


def check_faithfulness(
    sentences: Sequence[Sentence], sources: Mapping[str, str], *, min_support: float
) -> FaithfulnessReport:
    source_words = {source_id: set(content_tokens(text)) for source_id, text in sources.items()}
    everything = set().union(*source_words.values()) if source_words else set()

    checked = 0
    unsupported: list[SentenceSupport] = []
    for sentence in sentences:
        words = content_tokens(sentence.text)
        if len(words) < MIN_CONTENT_WORDS:
            continue  # too short to judge
        pool = set().union(*(source_words[s] for s in sentence.cited if s in source_words))
        pool = pool or everything
        support = sum(1 for word in words if word in pool) / len(words)
        checked += 1
        if support < min_support:
            unsupported.append(SentenceSupport(sentence.text, round(support, 3)))
    ratio = 1.0 if checked == 0 else (checked - len(unsupported)) / checked
    return FaithfulnessReport(checked, tuple(unsupported), round(ratio, 3))