# backend/app/ingestion/toc.py
"""Detect sections from a printed table of contents (TOC).

Recognised rows (the page number is the LAST number on the row):
    1. Water Technology ..... 2          numbered, dot leader
    1.1 Clay Technology 20               numbered, plain space (1.1 -> level 2)
    Chapter 2 Kandyan Kingdom 35         "Chapter/Unit/Lesson/Part/Section/Module N" prefix
    Water Technology ........ 2          UNNUMBERED rows are accepted only with a dot leader
A row may also be wrapped, with the page number alone on the next line.

The printed page is NOT the PDF page, so every entry is located by finding its heading near the
top of a body page; entries that cannot be found use the median offset of the found ones, kept
between their found neighbours so the pages never run backwards. If too few headings can be
found, nothing is returned (wrong pages are worse than no topics).

Fixes compared with the first version:
  * unnumbered dot-leader rows and "Chapter N" rows are now recognised;
  * a body line that merely STARTS with a heading ("Water Technology is the study of ...") no
    longer counts as that heading (it used to pin the topic to an earlier page);
  * entries that were not found are clamped between their neighbours instead of jumping around.

Pure functions: pages are lists of text lines, pages[0] is PDF page 1.
"""

import re
import statistics
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

MAX_SCAN_PAGES = 25
MIN_ENTRIES_PER_PAGE = 3
HEADING_SCAN_LINES = 15
PREFIX_MATCH_EXTRA_CHARS = 12  # a heading line may be at most this much longer than the title
_TRIM = " .\u00b7\u2026-\u2013\u2014_"

_DOTS = r"(?:\.{3,}|\u2026+|(?:\.\s){3,}|(?:\u00b7\s*){3,})"
_CHAPTER = r"(?:(?:chapter|unit|lesson|section|part|module)\s+)?"
# Between title and page: a dot leader, or just whitespace.
_LEADER = r"(?:\s*" + _DOTS + r"\s*|\s+)"

# Between a number and its title: "1.", "1)", "1 ", a spaced dash ("1 - ", "1 \u2013 "), or a dot
# glued to the title ("1.Water"). A dash needs spaces on both sides and a glued dot needs a
# letter after it, so "3-D Models" and "1.5Litres" are never read as numbered rows.
_NUM_SEP = r"(?:[.:)]?\s+|\s+[\u2013\u2014-]\s+|\.(?=[^\W\d_]))"

_NUMBERED_RE = re.compile(
    r"^\s*" + _CHAPTER + r"(?P<num>\d{1,3}(?:\.\d{1,3}){0,3})" + _NUM_SEP +
    r"(?P<title>[^\W\d_].*?)" + _LEADER + r"(?P<page>\d{1,4})\s*$",
    re.IGNORECASE,
)
_UNNUMBERED_RE = re.compile(
    r"^\s*(?P<title>[^\W\d_].*?)\s*" + _DOTS + r"\s*(?P<page>\d{1,4})\s*$"
)
_PAGE_ONLY_RE = re.compile(r"^\d{1,4}$")
_NUMBER_START_RE = re.compile(
    r"^\s*" + _CHAPTER + r"\d{1,3}(?:\.\d{1,3}){0,3}" + _NUM_SEP + r"\S", re.IGNORECASE
)
_LEADER_END_RE = re.compile(r"^\s*[^\W\d_].*" + _DOTS + r"\s*$")
_LEADING_NUMBER_RE = re.compile(
    r"^\s*" + _CHAPTER + r"\d{1,3}(?:\.\d{1,3})*" + _NUM_SEP, re.IGNORECASE
)


@dataclass(frozen=True, slots=True)
class TocEntry:
    number: str  # "" for unnumbered rows
    title: str
    level: int
    printed_page: int


def _key(text: str) -> str:
    """Matching key: NFC + casefold, letters/marks/digits only (ZWJ/ZWNJ kept for Sinhala)."""
    text = unicodedata.normalize("NFC", text).casefold()
    kept = (
        ch if unicodedata.category(ch)[0] in "LMN" or ch in "\u200c\u200d" else " " for ch in text
    )
    return " ".join("".join(kept).split())


def _match_row(line: str) -> tuple[str, str, str] | None:
    """(number, title, page) when the line is a TOC row."""
    found = _NUMBERED_RE.match(line)
    if found:
        return found["num"], found["title"], found["page"]
    found = _UNNUMBERED_RE.match(line)
    if found:
        return "", found["title"], found["page"]
    return None


def _join_wrapped(lines: Sequence[str]) -> list[str]:
    """Rejoin "1. Water Technology" + "2" that PDF extraction put on separate lines."""
    out: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if (
            out
            and _PAGE_ONLY_RE.match(line)
            and (_NUMBER_START_RE.match(out[-1]) or _LEADER_END_RE.match(out[-1]))
            and _match_row(out[-1]) is None
        ):
            out[-1] = f"{out[-1]} {line}"
        else:
            out.append(line)
    return out


def parse_toc_lines(lines: Sequence[str]) -> list[TocEntry]:
    entries: list[TocEntry] = []
    for line in _join_wrapped(lines):
        row = _match_row(line)
        if row is None:
            continue
        number, raw_title, page = row
        title = " ".join(raw_title.split()).strip(_TRIM)
        if len(title) < 3:
            continue
        level = number.count(".") + 1 if number else 1
        entries.append(TocEntry(number, title, level, int(page)))
    return entries


def find_toc(pages: Sequence[Sequence[str]], *, min_entries: int) -> tuple[list[TocEntry], int]:
    """TOC entries from the first pages, and the 1-based number of the last TOC page."""
    entries: list[TocEntry] = []
    last_page = 0
    for index in range(min(len(pages), MAX_SCAN_PAGES)):
        found = parse_toc_lines(pages[index])
        if len(found) >= MIN_ENTRIES_PER_PAGE or (entries and found):
            entries.extend(found)
            last_page = index + 1
        elif entries:
            break  # the TOC is contiguous: stop at the first page that is not part of it

    kept: list[TocEntry] = []
    for entry in entries:  # printed pages never decrease down a real TOC
        if not kept or entry.printed_page >= kept[-1].printed_page:
            kept.append(entry)
    return (kept, last_page) if len(kept) >= min_entries else ([], 0)


def _has_heading(lines: Sequence[str], key: str) -> bool:
    """Is `key` one of the first lines of the page (alone, or wrapped over 2-3 lines)?"""
    top = [_key(_LEADING_NUMBER_RE.sub("", line)) for line in lines[:HEADING_SCAN_LINES]]
    for i, candidate in enumerate(top):
        if not candidate:
            continue
        if candidate == key:
            return True
        # A heading with a short tail (a page number, a subtitle). A long sentence that merely
        # starts with the title is body text, not the heading.
        if (
            len(key) >= 8
            and candidate.startswith(key)
            and len(candidate) <= len(key) + PREFIX_MATCH_EXTRA_CHARS
        ):
            return True
        if i + 1 < len(top) and f"{candidate} {top[i + 1]}".strip() == key:
            return True  # heading wrapped over two lines
        if i + 2 < len(top) and f"{candidate} {top[i + 1]} {top[i + 2]}".strip() == key:
            return True  # ... or three
    return False


def detect_toc_sections(
    pages: Sequence[Sequence[str]], *, min_entries: int
) -> list[tuple[str, int, int]]:
    """[(title, level, pdf_page)] or [] when no reliable TOC was found."""
    entries, toc_last = find_toc(pages, min_entries=min_entries)
    if not entries:
        return []

    located: list[int | None] = []
    cursor = toc_last  # 0-based index of the first page after the TOC
    for entry in entries:
        key = _key(entry.title)
        hit = next((i for i in range(cursor, len(pages)) if _has_heading(pages[i], key)), None)
        if hit is not None:
            cursor = hit  # siblings may share a page, so do not advance past it
        located.append(None if hit is None else hit + 1)

    matched = [(e, p) for e, p in zip(entries, located, strict=True) if p is not None]
    if len(matched) < max(2, len(entries) // 3):
        return []
    offset = int(statistics.median(p - e.printed_page for e, p in matched))

    result: list[tuple[str, int, int]] = []
    for index, (entry, page) in enumerate(zip(entries, located, strict=True)):
        if page is None:
            # Stay between the nearest found neighbours so pages never run backwards.
            low = max((p for p in located[:index] if p is not None), default=toc_last + 1)
            high = min((p for p in located[index + 1 :] if p is not None), default=len(pages))
            page = min(max(entry.printed_page + offset, low), max(high, low))
        result.append((entry.title, entry.level, min(max(page, toc_last + 1), len(pages))))
    return result
