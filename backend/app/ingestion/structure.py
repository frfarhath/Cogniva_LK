# backend/app/ingestion/structure.py
"""Detects a PDF's section structure: the outline first, heading fonts second.

Pure rules (no PDF needed, easy to test):
  * clean_title / strip_numbering / normalize_title: tidy a heading and build its matching key.
  * build_sections: filter, collapse repeats, cap the count and compute page ranges.
  * sections_from_outline / sections_from_fonts: turn PDF data into raw section candidates.

Rules worth knowing:
  * Numbering such as "Chapter 3:", "2.1" or "IV." is removed from titles. Roman numerals must be
    UPPERCASE and followed by punctuation, so words like "Civil" are never touched.
  * Matching keys use NFC + casefold only. NFKC is NOT used and U+200C/U+200D are kept, because
    Sinhala/Tamil text depends on them. Edge trimming only removes punctuation, symbols and
    spaces, never combining marks.
  * Generic titles ("Introduction", "Contents", "References", ...) are dropped: they would merge
    unrelated documents into one topic. The list is English only.
  * Consecutive sections with the same title collapse into one. That handles running page headers
    and slide decks that repeat a title over several slides. Titles that appear again later after
    a different section are kept, so they can still group into one topic.
  * A section's page range runs from its start page to the start page of the next section with
    the same or a higher level. The boundary page therefore belongs to both sections.
  * Font detection: body size = the most common size by character count. Heading lines are at
    least `heading_size_ratio` times larger. Up to three heading sizes become levels 1-3. A lone
    large title on page 1-2 (the document title) is ignored. Text repeated on many pages (running
    headers/footers) is ignored. Bold body-size lines are only a fallback when no size-based
    headings exist and bold text is not the norm.

Known limits: scanned PDFs have no text to inspect; legacy-font PDFs may give garbled titles.
The timeout is cooperative (checked between pages), like text extraction.
"""

import logging
import math
import re
import time
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.ingestion.errors import IngestionError
from app.ingestion.pdf import open_locked
from app.ingestion.text import normalize_text
from app.ingestion.toc import detect_toc_sections

logger = logging.getLogger(__name__)

STAGE = "extracting_topics"
METHOD_OUTLINE = "outline"
METHOD_HEADING = "heading"
METHOD_TOC = "toc"

BOLD_FLAG = 16  # PyMuPDF span flag bit for bold
MAX_FONT_LEVELS = 3
BOLD_ONLY_MAX_CHARS = 60
BOLD_MAX_LINE_FRACTION = 0.3
REPEAT_PAGE_FRACTION = 0.25
REPEAT_MIN_PAGES = 5
BODY_SIZE_TOLERANCE = 0.98

GENERIC_TITLES = frozenset(
    {
        "abstract",
        "acknowledgements",
        "acknowledgments",
        "answers",
        "appendix",
        "bibliography",
        "conclusion",
        "conclusions",
        "contents",
        "exercises",
        "foreword",
        "glossary",
        "index",
        "introduction",
        "key terms",
        "learning objectives",
        "notes",
        "objectives",
        "overview",
        "preface",
        "questions",
        "references",
        "review questions",
        "summary",
        "table of contents",
    }
)

# Characters trimmed from title edges: punctuation, symbols, and spaces.
# Brackets and quotes are preserved.
_EDGE_CATEGORIES = frozenset({"Pc", "Pd", "Po", "Sm", "Sc", "Sk", "So", "Zs", "Zl", "Zp"})

_NUMBERING_RE = re.compile(
    r"^(?:(?i:chapter|unit|section|lesson|part|module|topic)\s+)?"
    r"(?:\d{1,3}(?:\.\d{1,3})*|[IVXLC]{1,6}(?=[.):\-]))"
    r"(?:\s*[.:)\-\u2013\u2014]\s*|\s+|$)"
)


@dataclass(frozen=True, slots=True)
class StructureLimits:
    """Tunable detection limits. Defaults match the settings defaults."""

    min_outline_entries: int = 3
    max_level: int = 2
    min_name_chars: int = 3
    max_name_chars: int = 120
    max_sections: int = 300
    heading_size_ratio: float = 1.15


@dataclass(frozen=True, slots=True)
class RawSection:
    """A heading candidate before cleaning. `page` is 1-based."""

    title: str
    level: int
    page: int
    method: str


@dataclass(frozen=True, slots=True)
class DetectedSection:
    """A cleaned section with its page range (1-based, inclusive)."""

    ordinal: int
    title: str
    normalized_title: str
    level: int
    start_page: int
    end_page: int
    method: str


@dataclass(frozen=True, slots=True)
class LineInfo:
    """One text line with the font facts needed to guess whether it is a heading."""

    page: int
    block: int
    text: str
    size: float
    bold: bool


@dataclass(frozen=True, slots=True)
class _Candidate:
    title: str
    normalized: str
    level: int
    page: int
    method: str


# ---- Title cleaning -------------------------------------------------------------------------


def _collapse_spaces(text: str) -> str:
    return " ".join(text.split())


def _strip_edges(text: str) -> str:
    start, end = 0, len(text)
    while start < end and unicodedata.category(text[start]) in _EDGE_CATEGORIES:
        start += 1
    while end > start and unicodedata.category(text[end - 1]) in _EDGE_CATEGORIES:
        end -= 1
    return text[start:end]


def strip_numbering(title: str) -> str:
    """Remove one leading chapter/section number such as 'Chapter 3:', '2.1' or 'IV.'."""
    return _NUMBERING_RE.sub("", title, count=1)


def clean_title(raw: str, *, min_chars: int, max_chars: int) -> str | None:
    """A tidy display title, or None when the text is not a plausible heading."""
    text = unicodedata.normalize("NFC", raw)
    text = "".join(" " if unicodedata.category(ch) == "Cc" else ch for ch in text)
    text = _strip_edges(_collapse_spaces(text))
    text = _strip_edges(_collapse_spaces(strip_numbering(text)))
    if not text or len(text) > max_chars:
        return None
    letters = sum(1 for ch in text if unicodedata.category(ch)[0] in "LM")
    if letters < min_chars:
        return None
    return text


def normalize_title(title: str) -> str:
    """The key used to match equal titles across documents."""
    text = unicodedata.normalize("NFC", title).casefold()
    return _strip_edges(_collapse_spaces(unicodedata.normalize("NFC", text)))


# ---- Building sections ----------------------------------------------------------------------


def _select(candidates: Sequence[_Candidate], max_level: int) -> list[_Candidate]:
    """Keep levels up to max_level and collapse consecutive sections with the same title."""
    selected: list[_Candidate] = []
    for candidate in candidates:
        if candidate.level > max_level:
            continue
        if selected and selected[-1].normalized == candidate.normalized:
            continue
        selected.append(candidate)
    return selected


def build_sections(
    raw: Sequence[RawSection], page_count: int, limits: StructureLimits
) -> list[DetectedSection]:
    """Clean raw candidates, enforce limits and compute each section's page range."""
    candidates: list[_Candidate] = []
    for item in raw:
        if item.level < 1 or not 1 <= item.page <= page_count:
            continue
        title = clean_title(
            item.title, min_chars=limits.min_name_chars, max_chars=limits.max_name_chars
        )
        if title is None:
            continue
        normalized = normalize_title(title)
        if not normalized or normalized in GENERIC_TITLES:
            continue
        candidates.append(_Candidate(title, normalized, item.level, item.page, item.method))
    candidates.sort(key=lambda candidate: candidate.page)  # stable: keeps order within a page

    max_level = limits.max_level
    selected = _select(candidates, max_level)
    while len(selected) > limits.max_sections and max_level > 1:
        max_level -= 1  # too many sections: drop the deepest level first
        selected = _select(candidates, max_level)
    selected = selected[: limits.max_sections]

    sections: list[DetectedSection] = []
    for index, candidate in enumerate(selected):
        end_page = page_count
        for later in selected[index + 1 :]:
            if later.level <= candidate.level:
                end_page = max(later.page, candidate.page)
                break
        sections.append(
            DetectedSection(
                ordinal=index,
                title=candidate.title,
                normalized_title=candidate.normalized,
                level=candidate.level,
                start_page=candidate.page,
                end_page=end_page,
                method=candidate.method,
            )
        )
    return sections


# ---- Outline --------------------------------------------------------------------------------


def sections_from_outline(toc: Sequence[Sequence[Any]], page_count: int) -> list[RawSection]:
    """Turn PyMuPDF get_toc() entries [level, title, page, ...] into raw sections.

    Malformed entries and entries whose page is missing or out of range are skipped.
    """
    sections: list[RawSection] = []
    for entry in toc:
        try:
            level, title, page = entry[0], entry[1], entry[2]
        except (TypeError, IndexError):
            continue
        if not (isinstance(level, int) and isinstance(title, str) and isinstance(page, int)):
            continue
        if level < 1 or not 1 <= page <= page_count:
            continue
        sections.append(RawSection(title, level, page, METHOD_OUTLINE))
    return sections


# ---- Heading fonts --------------------------------------------------------------------------

_Group = tuple[int, float, str]  # (page, rounded size, joined text)


def _body_size(lines: Sequence[LineInfo]) -> float | None:
    weights: Counter[float] = Counter()
    for line in lines:
        weights[round(line.size, 1)] += len(line.text.strip())
    if not weights:
        return None
    size, weight = weights.most_common(1)[0]
    return size if weight > 0 else None


def _collect_groups(
    lines: Sequence[LineInfo], is_candidate: Callable[[LineInfo, str], bool]
) -> list[_Group]:
    """Group directly adjacent candidate lines (same page, block and size) into one heading."""
    groups: list[list[Any]] = []  # [page, block, size, parts]
    previous_was_candidate = False
    for line in lines:
        text = line.text.strip()
        if not text or not is_candidate(line, text):
            previous_was_candidate = False
            continue
        size = round(line.size, 1)
        last = groups[-1] if groups else None
        if (
            previous_was_candidate
            and last is not None
            and last[0] == line.page
            and last[1] == line.block
            and last[2] == size
        ):
            last[3].append(text)
        else:
            groups.append([line.page, line.block, size, [text]])
        previous_was_candidate = True
    return [(page, size, " ".join(parts)) for page, _block, size, parts in groups]


def _group_key(text: str) -> str:
    return normalize_title(strip_numbering(text))


def _drop_repeated(groups: Sequence[_Group], page_count: int) -> list[_Group]:
    """Remove text that repeats on many pages (running headers and footers)."""
    pages_by_key: defaultdict[str, set[int]] = defaultdict(set)
    for page, _size, text in groups:
        pages_by_key[_group_key(text)].add(page)
    threshold = max(REPEAT_MIN_PAGES, math.ceil(REPEAT_PAGE_FRACTION * page_count))
    return [group for group in groups if len(pages_by_key[_group_key(group[2])]) < threshold]


def _drop_document_title(groups: Sequence[_Group]) -> list[_Group]:
    """Ignore a single largest heading on page 1-2: it is the document title, not a chapter."""
    sizes = sorted({size for _page, size, _text in groups}, reverse=True)
    if len(sizes) < 2:
        return list(groups)
    largest = [group for group in groups if group[1] == sizes[0]]
    if len(largest) == 1 and largest[0][0] <= 2:
        return [group for group in groups if group[1] != sizes[0]]
    return list(groups)


def sections_from_fonts(
    lines: Sequence[LineInfo], page_count: int, limits: StructureLimits
) -> list[RawSection]:
    """Guess headings from font sizes (and, as a fallback, bold short lines)."""
    body = _body_size(lines)
    if body is None:
        return []

    def is_size_heading(line: LineInfo, text: str) -> bool:
        return (
            len(text) <= limits.max_name_chars
            and round(line.size, 1) >= body * limits.heading_size_ratio
        )

    size_groups = _drop_repeated(_collect_groups(lines, is_size_heading), page_count)
    size_groups = _drop_document_title(size_groups)
    if size_groups:
        sizes = sorted({size for _page, size, _text in size_groups}, reverse=True)
        level_of = {size: rank for rank, size in enumerate(sizes[:MAX_FONT_LEVELS], start=1)}
        return [
            RawSection(text, level_of[size], page, METHOD_HEADING)
            for page, size, text in size_groups
            if size in level_of
        ]

    bold_lines = sum(1 for line in lines if line.bold)
    if bold_lines > BOLD_MAX_LINE_FRACTION * len(lines):
        return []  # bold is the norm in this document, so it says nothing about headings

    def is_bold_heading(line: LineInfo, text: str) -> bool:
        return (
            line.bold
            and round(line.size, 1) >= body * BODY_SIZE_TOLERANCE
            and len(text) <= min(BOLD_ONLY_MAX_CHARS, limits.max_name_chars)
            and not text.endswith((".", ",", ";", ":"))
        )

    bold_groups = _drop_repeated(_collect_groups(lines, is_bold_heading), page_count)
    return [RawSection(text, 1, page, METHOD_HEADING) for page, _size, text in bold_groups]


def sections_from_toc(
    lines: Sequence[LineInfo], page_count: int, limits: StructureLimits
) -> list[RawSection]:
    """Sections from a printed table of contents, located in the body by their headings."""
    pages: list[list[str]] = [[] for _ in range(page_count)]
    for line in lines:
        if 1 <= line.page <= page_count:
            pages[line.page - 1].append(line.text)
    found = detect_toc_sections(pages, min_entries=limits.min_outline_entries)
    return [RawSection(title, level, page, METHOD_TOC) for title, level, page in found]

# ---- Reading a real PDF ---------------------------------------------------------------------


def _is_bold(span: dict[str, Any]) -> bool:
    return (
        bool(int(span.get("flags", 0)) & BOLD_FLAG)
        or "bold" in str(span.get("font", "")).lower()
    )


def _page_lines(data: dict[str, Any], page_number: int) -> list[LineInfo]:
    """Flatten a page's get_text('dict') result into LineInfo records."""
    result: list[LineInfo] = []
    for block_index, block in enumerate(data.get("blocks", [])):
        if block.get("type") != 0:  # 0 = text block; others are images
            continue
        for line in block.get("lines", []):
            all_spans = line.get("spans", [])
            spans = [span for span in all_spans if str(span.get("text", "")).strip()]
            if not spans:
                continue
            text = normalize_text("".join(str(span.get("text", "")) for span in all_spans))
            dominant = max(spans, key=lambda span: len(str(span["text"]).strip()))
            size = float(dominant.get("size", 0))
            if not text or size <= 0:
                continue
            result.append(
                LineInfo(
                    page=page_number,
                    block=block_index,
                    text=text,
                    size=size,
                    bold=all(_is_bold(span) for span in spans),
                )
            )
    return result


def _read_toc(document: Any) -> list[Any]:
    try:
        return list(document.get_toc(simple=True))
    except Exception:
        logger.warning("toc_read_failed", exc_info=True)
        return []


def _read_lines(document: Any, deadline: float) -> list[LineInfo]:
    lines: list[LineInfo] = []
    for index in range(document.page_count):
        if time.monotonic() >= deadline:
            raise IngestionError(
                STAGE,
                "structure_timeout",
                "Detecting the document structure took too long and was stopped.",
            )
        try:
            data = document.load_page(index).get_text("dict")
        except Exception:
            logger.warning("page_structure_unreadable", extra={"page": index + 1}, exc_info=True)
            continue  # text extraction already succeeded; one odd page adds no headings
        lines.extend(_page_lines(data, index + 1))
    return lines


def extract_structure(
    path: Path, *, timeout_seconds: int, limits: StructureLimits
) -> list[DetectedSection]:
    """Detect sections of one stored PDF. May return an empty list (no headings found).

    Raises IngestionError for unreadable or password-protected files and for timeouts.
    """
    with open_locked(path, STAGE) as document:
        deadline = time.monotonic() + timeout_seconds
        page_count = document.page_count
        outline = build_sections(
            sections_from_outline(_read_toc(document), page_count), page_count, limits
        )
        if len(outline) >= limits.min_outline_entries:
            return outline
        lines = _read_lines(document, deadline)
        from_toc = build_sections(
        sections_from_toc(lines, page_count, limits),
        page_count,
        limits,
        )
    if len(from_toc) >= limits.min_outline_entries:
        return from_toc

    from_fonts = build_sections(
        sections_from_fonts(lines, page_count, limits),
        page_count,
        limits,
    )
    return from_fonts or from_toc or outline