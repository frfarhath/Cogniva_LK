# backend/tests/pdf_factory.py
"""Builds small real PDFs for tests (using PyMuPDF itself)."""

import pymupdf

PAGE_RECT = pymupdf.Rect(50, 50, 545, 790)
BODY_RECT = pymupdf.Rect(50, 100, 545, 790)


def make_pdf(pages: list[str]) -> bytes:
    """One PDF page per string. An empty string gives a blank page (no extractable text)."""
    document = pymupdf.open()
    try:
        for text in pages:
            page = document.new_page()
            if text:
                unused_space = page.insert_textbox(PAGE_RECT, text, fontsize=10)
                if unused_space < 0:
                    raise ValueError("Test text does not fit on one page; shorten it.")
        return document.tobytes()
    finally:
        document.close()


def make_structured_pdf(
    pages: list[tuple[str | None, str]],
    *,
    heading_size: float = 20,
    heading_font: str = "helv",
    body_size: float = 10,
    toc: list[list] | None = None,
) -> bytes:
    """One page per (heading, body). The heading is drawn above the body text.

    `toc` is an optional PDF outline: [[level, title, page_number], ...]. Use heading_font="hebo"
    (Helvetica-Bold) with heading_size == body_size to get bold-only headings.
    """
    document = pymupdf.open()
    try:
        for heading, body in pages:
            page = document.new_page()
            if heading:
                page.insert_text((50, 70), heading, fontsize=heading_size, fontname=heading_font)
            if body:
                unused_space = page.insert_textbox(BODY_RECT, body, fontsize=body_size)
                if unused_space < 0:
                    raise ValueError("Test text does not fit on one page; shorten it.")
        if toc:
            document.set_toc(toc)
        return document.tobytes()
    finally:
        document.close()


def make_encrypted_pdf(user_password: str = "secret") -> bytes:
    """A PDF that needs a password to open."""
    document = pymupdf.open()
    try:
        page = document.new_page()
        page.insert_text((72, 72), "hidden text")
        return document.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw=user_password,
            owner_pw="owner-secret-password",
        )
    finally:
        document.close()