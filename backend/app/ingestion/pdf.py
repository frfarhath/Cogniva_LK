# backend/app/ingestion/pdf.py
"""PDF inspection and page-by-page text extraction with PyMuPDF.

PyMuPDF does not support running on multiple threads (doing so may crash Python), so every call
that touches a PDF holds one process-wide lock. Extraction is therefore serialized even when
several ingestion workers are running. PyMuPDF is licensed AGPL-3.0 (or commercially).

The extraction timeout is cooperative: it is checked between pages, because MuPDF's C code cannot
be interrupted from Python.
"""

import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pymupdf

from app.ingestion.errors import IngestionError
from app.ingestion.text import normalize_text

try:
    pymupdf.TOOLS.mupdf_display_errors(False)  # we report errors ourselves
except Exception:  # noqa: S110  (cosmetic: older/newer builds may not expose this)
    pass

_PYMUPDF_LOCK = threading.Lock()


def _open(path: Path, stage: str) -> "pymupdf.Document":
    try:
        document = pymupdf.open(str(path))
    except Exception:
        raise IngestionError(
            stage, "corrupt_pdf", "The file could not be read as a PDF. It may be damaged."
        ) from None
    if not document.is_pdf:
        document.close()
        raise IngestionError(stage, "corrupt_pdf", "The file is not a readable PDF document.")
    if document.needs_pass:
        document.close()
        raise IngestionError(
            stage,
            "password_protected",
            "The PDF is password protected. Remove the password and upload it again.",
        )
    return document


@contextmanager
def open_locked(path: Path, stage: str) -> Iterator["pymupdf.Document"]:
    """Open a PDF while holding the process-wide PyMuPDF lock; the file is always closed.

    Callers that need a deadline should start their clock INSIDE the with-block, because waiting
    for the lock must not eat into the time budget.
    """
    with _PYMUPDF_LOCK:
        document = _open(path, stage)
        try:
            yield document
        finally:
            document.close()


def inspect_pdf(path: Path, *, max_pages: int) -> int:
    """Validate that the PDF opens, is not password protected, and has an acceptable size."""
    with _PYMUPDF_LOCK:
        document = _open(path, "validating")
        try:
            page_count = document.page_count
            if page_count == 0:
                raise IngestionError("validating", "empty_pdf", "The PDF contains no pages.")
            if page_count > max_pages:
                raise IngestionError(
                    "validating",
                    "too_many_pages",
                    f"The PDF has {page_count} pages; the limit is {max_pages}.",
                )
            return page_count
        finally:
            document.close()


def extract_pages(path: Path, *, timeout_seconds: int, max_chars: int) -> list[tuple[int, str]]:
    """Return [(page_number, normalized_text)] for every page. Pages without text give ''."""
    with _PYMUPDF_LOCK:
        deadline = time.monotonic() + timeout_seconds  # starts after the lock is acquired
        document = _open(path, "extracting")
        try:
            pages: list[tuple[int, str]] = []
            total_chars = 0
            for index in range(document.page_count):
                if time.monotonic() >= deadline:
                    raise IngestionError(
                        "extracting",
                        "extraction_timeout",
                        "Text extraction took too long and was stopped.",
                    )
                try:
                    raw_text = document.load_page(index).get_text("text")
                except Exception:
                    raise IngestionError(
                        "extracting",
                        "page_extraction_failed",
                        f"Page {index + 1} could not be read.",
                    ) from None
                text = normalize_text(raw_text)
                total_chars += len(text)
                if total_chars > max_chars:
                    raise IngestionError(
                        "extracting",
                        "text_too_large",
                        "The document contains more text than the configured limit.",
                    )
                pages.append((index + 1, text))
            return pages
        finally:
            document.close()