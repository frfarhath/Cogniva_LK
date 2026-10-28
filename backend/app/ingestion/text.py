# backend/app/ingestion/text.py
"""Text normalization: removes extraction noise without changing meaning.

Deliberately NOT done:
  * NFKC normalization (it would turn superscripts like "x²" into "x2").
  * Removing U+200C / U+200D. Sinhala, Tamil and Arabic text depend on them.
  * Joining hyphenated words when the next line starts with a capital letter, because
    that is usually a real compound ("well-\\nKnown").
"""

import re
import unicodedata

_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}
_CONTROL_RE = re.compile(r"[\x00-\x08\x0e-\x1f\x7f]")
_HORIZONTAL_SPACE_RE = re.compile(r"[ \t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]+")
_HYPHEN_BREAK_RE = re.compile(r"(?<=[A-Za-z])-\n(?=[a-z])")
_EXTRA_BLANK_LINES_RE = re.compile(r"\n{3,}")


def normalize_text(raw: str) -> str:
    """Return cleaned page text. Line breaks are kept (paragraphs and headings matter later)."""
    text = unicodedata.normalize("NFC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x0b", "\n").replace("\x0c", "\n")
    text = text.replace("\u00ad", "").replace("\u200b", "").replace("\ufeff", "")
    for ligature, replacement in _LIGATURES.items():
        text = text.replace(ligature, replacement)
    text = _CONTROL_RE.sub("", text)
    text = _HORIZONTAL_SPACE_RE.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = _HYPHEN_BREAK_RE.sub("", text)
    text = _EXTRA_BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()