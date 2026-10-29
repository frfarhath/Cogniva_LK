# backend/app/grounding/citations.py
"""Check that an answer's citations point at real sources and that quoted text is really there."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.grounding.text import Sentence, is_substantive, word_tokens

_QUOTE_RE = re.compile(r"[\u201c\"]([^\u201d\"]{20,}?)[\u201d\"]")
MIN_QUOTE_WORDS = 4


@dataclass(frozen=True, slots=True)
class CitationReport:
    cited_ids: tuple[str, ...]
    invalid_ids: tuple[str, ...]  # cited but not among the sources
    uncited_sentences: tuple[str, ...]
    quotes_not_found: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return bool(self.cited_ids) and not (
            self.invalid_ids or self.uncited_sentences or self.quotes_not_found
        )


def _normalized(text: str) -> str:
    return " ".join(word_tokens(text))


def verify_citations(sentences: Sequence[Sentence], sources: Mapping[str, str]) -> CitationReport:
    """Every substantive sentence needs a valid citation; quotes must appear in a cited source."""
    normalized_sources = {source_id: _normalized(text) for source_id, text in sources.items()}
    cited: list[str] = []
    invalid: list[str] = []
    uncited: list[str] = []
    missing_quotes: list[str] = []

    for sentence in sentences:
        for source_id in sentence.cited:
            bucket = cited if source_id in sources else invalid
            if source_id not in bucket:
                bucket.append(source_id)
        if not sentence.cited and is_substantive(sentence):
            uncited.append(sentence.text)

        candidates = [normalized_sources[s] for s in sentence.cited if s in normalized_sources]
        candidates = candidates or list(normalized_sources.values())
        for match in _QUOTE_RE.finditer(sentence.text):
            quote = _normalized(match.group(1))
            if len(quote.split()) >= MIN_QUOTE_WORDS and not any(quote in c for c in candidates):
                missing_quotes.append(match.group(1))

    return CitationReport(tuple(cited), tuple(invalid), tuple(uncited), tuple(missing_quotes))