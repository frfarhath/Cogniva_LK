# backend/app/grounding/text.py
"""Tokenizing and sentence splitting shared by the citation and faithfulness checks.

Citations are written as [S1], [S1][S2] or [S1, S2]. Tokenizing keeps letters, combining marks and
digits (and ZWJ/ZWNJ), so Sinhala and Tamil words are not cut apart. The stop-word list is
English only.
"""

import re
import unicodedata
from dataclasses import dataclass

_MARKER = r"\[\s*S\d+(?:\s*,\s*S\d+)*\s*\]"
_MARKER_RE = re.compile(_MARKER)
_MARKERS_AFTER_PUNCT_RE = re.compile(rf"([.!?])\s*((?:{_MARKER}\s*)+)")
_SENTENCE_BREAK_RE = re.compile(r"(?<=[.!?])\s+")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([.!?,;:])")
_SOURCE_ID_RE = re.compile(r"S(\d+)")

STOPWORDS = frozenset(
    "a an and are as at be been but by can could did do does for from had has have he her his "
    "how i if in into is it its may might more most no not of on or our she should so some such "
    "than that the their them then there these they this those to was we were what when where "
    "which while who whom why will with would you your also about after all any because both "
    "each few other over same too very".split()
)
_SUFFIXES = ("ing", "ed", "es", "s")


@dataclass(frozen=True, slots=True)
class Sentence:
    text: str  # without citation markers
    cited: tuple[str, ...]  # unique ids such as "S1", in order of appearance


def extract_marker_ids(text: str) -> list[str]:
    ids: list[str] = []
    for marker in _MARKER_RE.finditer(text):
        for number in _SOURCE_ID_RE.finditer(marker.group()):
            source_id = f"S{int(number.group(1))}"
            if source_id not in ids:
                ids.append(source_id)
    return ids


def split_sentences(answer: str) -> list[Sentence]:
    """Split an answer into sentences, attaching the citations written in or after each one."""
    sentences: list[Sentence] = []
    for line in answer.splitlines():
        line = line.strip().lstrip("-*\u2022").strip()
        if not line:
            continue
        # "ATP. [S1]" and "ATP [S1]." both become "ATP [S1]."
        line = _MARKERS_AFTER_PUNCT_RE.sub(lambda m: f" {m.group(2).strip()}{m.group(1)} ", line)
        for part in _SENTENCE_BREAK_RE.split(line):
            part = part.strip()
            if not part:
                continue
            plain = " ".join(_MARKER_RE.sub(" ", part).split())
            plain = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", plain)
            if plain:
                sentences.append(Sentence(plain, tuple(extract_marker_ids(part))))
    return sentences


def word_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    current: list[str] = []
    for character in text:
        if unicodedata.category(character)[0] in "LMN" or character in "\u200c\u200d":
            current.append(character)
        elif current:
            tokens.append("".join(current))
            current = []
    if current:
        tokens.append("".join(current))
    return [unicodedata.normalize("NFC", token).casefold() for token in tokens]


def _stem(token: str) -> str:
    if token.isascii() and token.isalpha():
        for suffix in _SUFFIXES:
            if len(token) > 4 and token.endswith(suffix):
                return token[: -len(suffix)]
    return token


def content_tokens(text: str) -> list[str]:
    """Meaningful words: no stop words, no tiny words (numbers always count), lightly stemmed."""
    return [
        _stem(token)
        for token in word_tokens(text)
        if token not in STOPWORDS and (len(token) >= 3 or any(c.isdigit() for c in token))
    ]


def is_substantive(sentence: Sentence) -> bool:
    return len(word_tokens(sentence.text)) >= 3