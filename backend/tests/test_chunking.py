# backend/tests/test_chunking.py
"""Chunking rules."""

import pytest

from app.ingestion.chunking import chunk_pages, split_text


def test_short_text_is_one_chunk():
    assert split_text("Hello world.", chunk_size=200, overlap=30) == ["Hello world."]


def test_blank_text_gives_no_chunks():
    assert split_text("  \n ", chunk_size=200, overlap=30) == []


def test_chunks_respect_size_and_cover_every_word():
    words = [f"word{i}" for i in range(400)]
    chunks = split_text(" ".join(words), chunk_size=200, overlap=40)
    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 200 for chunk in chunks)
    assert set(" ".join(chunks).split()) == set(words)


def test_consecutive_chunks_overlap():
    words = [f"word{i}" for i in range(400)]
    chunks = split_text(" ".join(words), chunk_size=200, overlap=40)
    for previous, following in zip(chunks, chunks[1:], strict=False):
        assert previous.split()[-1] in following.split()


def test_unbroken_text_is_hard_split_and_terminates():
    chunks = split_text("a" * 1000, chunk_size=200, overlap=30)
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert "".join(chunks) == "a" * 1000


def test_paragraph_boundaries_are_preferred():
    paragraph = ("sentence one is here. " * 5).strip()
    text = f"{paragraph}\n\n{paragraph}\n\n{paragraph}"
    chunks = split_text(text, chunk_size=250, overlap=20)
    assert chunks[0] == f"{paragraph}\n\n{paragraph}"


@pytest.mark.parametrize(("size", "overlap"), [(1, 0), (100, 100), (100, -1)])
def test_invalid_parameters_rejected(size, overlap):
    with pytest.raises(ValueError):
        split_text("some text", chunk_size=size, overlap=overlap)


def test_chunk_pages_numbers_chunks_sequentially_and_skips_junk():
    pages = [
        (1, "Alpha beta gamma delta epsilon."),
        (2, ""),
        (3, "12"),
        (4, "Zeta eta theta iota kappa."),
    ]
    chunks = chunk_pages(pages, chunk_size=200, overlap=30)
    assert [(c.chunk_index, c.page_number) for c in chunks] == [(0, 1), (1, 4)]


def test_chunks_never_cross_pages():
    page_one = " ".join(f"p1w{i}" for i in range(120))
    page_two = " ".join(f"p2w{i}" for i in range(120))
    chunks = chunk_pages([(1, page_one), (2, page_two)], chunk_size=200, overlap=30)
    assert {c.page_number for c in chunks} == {1, 2}
    for chunk in chunks:
        marker = f"p{chunk.page_number}w"
        other = "p2w" if chunk.page_number == 1 else "p1w"
        assert marker in chunk.content
        assert other not in chunk.content
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))