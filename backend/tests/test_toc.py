#backend/tests/test_toc.py
from app.ingestion.structure import StructureLimits, extract_structure
from app.ingestion.toc import detect_toc_sections, parse_toc_lines
from tests.pdf_factory import make_pdf

TOC = ["Contents", "1. Water Technology 1", "1.1 Clay Technology 2", "2. Kandyan Kingdom 3"]


def test_parses_numbers_levels_dot_leaders_and_wrapped_pages():
    lines = ["1. Water Technology ........ 2",
              "1.1 Clay Technology", "20", 
              "Not a row", "2.3 World War 2 47"]
    got = [(e.title, e.level, e.printed_page) for e in parse_toc_lines(lines)]
    assert got == [("Water Technology", 1, 2), ("Clay Technology", 2, 20), ("World War 2", 2, 47)]


def test_sinhala_titles_are_accepted():
    title = "\u0dc1\u0dca\u200d\u0dbb\u0dd3 \u0dbd\u0d82\u0d9a\u0dcf\u0dc0"
    assert parse_toc_lines([f"1. {title} 5"])[0].title == title


def test_printed_pages_are_mapped_to_pdf_pages_using_the_body_headings():
    pages = [TOC, ["Water Technology", "text"], 
             ["Clay Technology", "text"], ["Kandyan Kingdom", "x"]]
    assert detect_toc_sections(pages, min_entries=3) == [
        ("Water Technology", 1, 2), ("Clay Technology", 2, 3), ("Kandyan Kingdom", 1, 4),
    ]


def test_unlocatable_toc_gives_nothing():
    assert detect_toc_sections([TOC, ["unrelated"], ["text"]], min_entries=3) == []


def test_real_pdf_without_outline_uses_the_printed_toc(tmp_path):
    body = "Some readable body text for this page. " * 3
    data = make_pdf(["\n".join(TOC), f"Water Technology\n{body}", 
                     f"Clay Technology\n{body}", f"Kandyan Kingdom\n{body}"])
    path = tmp_path / "d.pdf"
    path.write_bytes(data)
    sections = extract_structure(path, timeout_seconds=30, limits=StructureLimits())
    assert [(s.title, s.start_page, s.method) for s in sections] == [
        ("Water Technology", 2, "toc"), ("Clay Technology", 3, "toc"), 
        ("Kandyan Kingdom", 4, "toc"),
    ]