# backend/app/grounding/boilerplate.py
"""Keep questions off book furniture: contents pages, front matter, and questions about the book.

Ported from StudyMate (`llm._INVALID_PATTERNS`, `rag_pipeline._SKIP_TOPICS`) with the defects fixed:
  * StudyMate matched substrings, so "authority", "expedition", "pageant", "pages of the
    Mahavamsa" and "acknowledgement of the treaty" were all rejected. Every pattern here is
    word-bounded, and the "who wrote / author of" patterns only fire when they name the book
    itself ("who wrote this textbook"), so "Who wrote the Mahavamsa?" stays valid.
  * StudyMate's context cleaner deleted everything after the word "preface" in a chunk. Nothing
    here rewrites text; chunks are only kept or dropped.

Pure functions, no database.
"""

import re
import unicodedata

from app.ingestion.toc import parse_toc_lines

TOC_ROWS_MIN = 3
TOC_ROW_FRACTION = 0.4  # share of a chunk's non-empty lines that must be contents rows
MAX_PRINTED_PAGE = 999  # "1. The Dutch took Galle in 1640" is a sentence, not a contents row

_BOOK = r"(?:this|the)\s+(?:book|textbook|workbook|document|pdf|publication)"

_METADATA_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bisbn\b",
        r"\bpage\s+(?:number|no)\b",
        r"\bhow\s+many\s+pages\b",
        r"\b(?:on|in)\s+(?:which|what)\s+page\b",
        r"\bwhat\s+page\b",
        r"\btable\s+of\s+contents\b",
        r"\b(?:publication\s+year|year\s+of\s+publication)\b",
        r"\b(?:publisher|copyright)\b",
        r"\bedition\b",
        r"\bpublications?\s+department\b",
        r"\bfor\s+free\s+distribution\b",
        r"\bauthors?\s+of\s+" + _BOOK + r"\b",
        r"\bwho\s+(?:wrote|published|authored|printed)\s+" + _BOOK + r"\b",
        r"\bname\s+of\s+(?:the\s+)?(?:book|textbook|workbook|chapter)\b",
        r"\bgrade\s+\d+\s+(?:textbook|book|workbook)\b",
    )
]

_FRONT_MATTER_HEADS = frozenset(
    {
        "contents",
        "table of contents",
        "foreword",
        "preface",
        "acknowledgements",
        "acknowledgments",
        "acknowledgement",
        "acknowledgment",
        "index",
        "bibliography",
        "references",
        "national anthem",
    }
)
_ISBN_RE = re.compile(r"\bISBN\b")
_RIGHTS_RE = re.compile(r"\ball\s+rights\s+reserved\b", re.IGNORECASE)


def is_metadata_question(question: str) -> bool:
    """True when the question asks about the book itself rather than its subject matter."""
    return any(pattern.search(question) for pattern in _METADATA_PATTERNS)


def _head_key(line: str) -> str:
    text = unicodedata.normalize("NFC", line).casefold()
    return " ".join("".join(c if c.isalpha() else " " for c in text).split())


def is_boilerplate_chunk(content: str) -> bool:
    """True for contents pages, copyright pages and chunks that open with a front-matter heading."""
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    if not lines:
        return True
    if _head_key(lines[0]) in _FRONT_MATTER_HEADS:
        return True
    if _ISBN_RE.search(content) or _RIGHTS_RE.search(content):
        return True
    rows = sum(1 for entry in parse_toc_lines(lines) if entry.printed_page <= MAX_PRINTED_PAGE)
    return rows >= TOC_ROWS_MIN and rows >= TOC_ROW_FRACTION * len(lines)


# ---- Visual material: questions must never depend on a figure or picture --------------------

_VISUAL_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        # Explicit figure references, e.g. Figure 2.1.
        r"\bfig(?:ure)?s?\.?\s*\d",

        # Direct references to visual material.
        # "image" is intentionally excluded because it has other meanings in science.
        r"\b(?:the|this|these|above|following|given|shown|attached|labelled|labeled)\s+"
        r"(?:figure|diagram|picture|illustration|photograph|photo|graph|chart|table|sketch|map)\b",

        # An image is considered visual when the wording clearly points to a displayed image.
        r"\b(?:shown|displayed|attached|provided|labelled|labeled)\s+"
        r"(?:above|below|here|in\s+)?(?:the\s+)?image\b",
        r"\b(?:look\s+at|refer\s+to|observe)\s+the\s+image\b",

        # Explicit descriptions of visual references.
        r"\b(?:shown|illustrated|depicted|pictured|drawn)\s+(?:above|below|in|here)\b",
        r"\b(?:in|from|using)\s+the\s+(?:figure|diagram|picture|image|graph|chart|table)\b",

        # Looking at a specific visual object, not just any sentence containing "look at".
        r"\b(?:look\s+at|refer\s+to|observe)\s+the\s+"
        r"(?:figure|diagram|picture|illustration|photograph|photo|graph|chart|table|sketch|map)\b",
    )
]
_POINT_LETTERS = re.compile(r"\b(?:points?|letters?|labels?)\s+[A-Z](?:\s*(?:,|and|&)\s*[A-Z])*\b")
_FIGURE_REF = re.compile(r"\bfig(?:ure)?s?\.?\s*\d", re.IGNORECASE)
MAX_FIGURE_REFS_PER_CHUNK = 1


def refers_to_visual(text: str) -> bool:
    """True when text points at a figure, diagram, picture or labelled points ("points D and E")."""
    return any(p.search(text) for p in _VISUAL_PATTERNS) or bool(_POINT_LETTERS.search(text))


def is_figure_heavy_chunk(content: str) -> bool:
    """A chunk that mostly describes figures is a poor source for questions."""
    return len(_FIGURE_REF.findall(content)) > MAX_FIGURE_REFS_PER_CHUNK
