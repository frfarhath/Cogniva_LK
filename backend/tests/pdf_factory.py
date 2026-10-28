# backend/tests/pdf_factory.py
"""Builds small real PDFs for tests (using PyMuPDF itself)."""

import pymupdf

PAGE_RECT = pymupdf.Rect(50, 50, 545, 790)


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