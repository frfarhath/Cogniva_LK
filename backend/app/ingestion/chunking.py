# backend/app/ingestion/chunking.py
"""Splits page text into bounded, overlapping chunks.

Rules:
  * A chunk never spans two pages, so every citation names exactly one page.
  * Chunk length is measured in characters and never exceeds chunk_size.
  * Break points are chosen in this order: paragraph break, line break, sentence end, space,
    and finally a hard cut for unbroken text.
  * Consecutive chunks overlap by about `overlap` characters, aligned to word starts.
  * Pieces with almost no letters or digits (page numbers, rules) are dropped.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

_SENTENCE_END_RE = re.compile(r"[.!?][\"')\]]?\s")
MIN_ALNUM_CHARS = 5


@dataclass(frozen=True, slots=True)
class PageChunk:
    chunk_index: int  # 0-based, sequential across the whole document
    page_number: int  # 1-based
    content: str


def _find_break(text: str, start: int, end: int, min_len: int) -> int:
    """Choose where to end a chunk that would otherwise be cut at `end`."""
    low = start + min_len
    window = text[low:end]
    position = window.rfind("\n\n")
    if position != -1:
        return low + position
    position = window.rfind("\n")
    if position != -1:
        return low + position
    sentence_ends = list(_SENTENCE_END_RE.finditer(window))
    if sentence_ends:
        return low + sentence_ends[-1].end()
    position = window.rfind(" ")
    if position != -1:
        return low + position
    return end


def _align_to_word_start(text: str, position: int, limit: int) -> int:
    """Move forward so a chunk does not begin in the middle of a word."""
    if position <= 0 or position >= limit:
        return position
    if not text[position - 1].isspace():
        while position < limit and not text[position].isspace():
            position += 1
    while position < limit and text[position].isspace():
        position += 1
    return position


def split_text(text: str, *, chunk_size: int, overlap: int) -> list[str]:
    if chunk_size < 2:
        raise ValueError("chunk_size must be at least 2")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between 0 and chunk_size - 1")

    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    length = len(text)
    min_len = chunk_size // 2
    start = 0
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            end = _find_break(text, start, end, min_len)
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        next_start = max(end - overlap, start + 1)  # always make progress
        start = _align_to_word_start(text, next_start, end)
    return chunks


def chunk_pages(
    pages: Sequence[tuple[int, str]], *, chunk_size: int, overlap: int
) -> list[PageChunk]:
    """Chunk every page separately and number the chunks sequentially."""
    chunks: list[PageChunk] = []
    for page_number, text in pages:
        for piece in split_text(text, chunk_size=chunk_size, overlap=overlap):
            if sum(1 for character in piece if character.isalnum()) < MIN_ALNUM_CHARS:
                continue
            chunks.append(PageChunk(len(chunks), page_number, piece))
    return chunks