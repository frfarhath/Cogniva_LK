# backend/tests/test_structure.py
"""Section structure detection: pure rules first, then real generated PDFs."""

import pytest

from app.ingestion.errors import IngestionError
from app.ingestion.structure import (
    LineInfo,
    RawSection,
    StructureLimits,
    build_sections,
    clean_title,
    extract_structure,
    normalize_title,
    sections_from_fonts,
    sections_from_outline,
    strip_numbering,
)
from tests.pdf_factory import make_encrypted_pdf, make_pdf, make_structured_pdf

LIMITS = StructureLimits()
BODY = "The cell is the basic unit of life and every organism is made of cells. " * 6
SINHALA = "\u0dc1\u0dca\u200d\u0dbb\u0dd3 \u0dbd\u0d82\u0d9a\u0dcf\u0dc0"  # contains a ZWJ


def outline(title, level=1, page=1):
    return RawSection(title, level, page, "outline")


# ---- Titles ----


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Chapter 3: Cell Biology", "Cell Biology"),
        ("2.1 Cell Structure", "Cell Structure"),
        ("1. Introduction", "Introduction"),
        ("IV. Genetics", "Genetics"),
        ("Part II: Genetics", "Genetics"),
        ("3D Printing", "3D Printing"),
        ("2020 Census", "2020 Census"),
        ("Civil War", "Civil War"),
        ("CIVIL LAW", "CIVIL LAW"),
        ("Chapter Summary", "Chapter Summary"),
        ("Chapter 3", ""),
    ],
)
def test_strip_numbering(raw, expected):
    assert strip_numbering(raw) == expected


def test_clean_title_tidies_and_keeps_brackets():
    assert clean_title("  2.1 Cell   Structure: ", min_chars=3, max_chars=120) == "Cell Structure"
    assert clean_title("Cells (mitosis)", min_chars=3, max_chars=120) == "Cells (mitosis)"


@pytest.mark.parametrize("raw", ["42", "ab", "x" * 121, "   ", "...", "Chapter 3"])
def test_clean_title_rejects_non_headings(raw):
    assert clean_title(raw, min_chars=3, max_chars=120) is None


def test_sinhala_title_keeps_joiner_and_marks():
    assert clean_title(SINHALA, min_chars=3, max_chars=120) == SINHALA
    assert normalize_title(SINHALA) == SINHALA
    assert "\u200d" in normalize_title(SINHALA)


def test_normalize_title_casefolds_and_trims():
    assert normalize_title("  Cell   Biology. ") == "cell biology"


# ---- build_sections ----


def test_page_ranges_follow_levels():
    raw = [outline("Cells", 1, 1), outline("Cell Membrane", 2, 2), outline("Genetics", 1, 5)]
    sections = build_sections(raw, 8, LIMITS)
    assert [(s.title, s.level, s.start_page, s.end_page) for s in sections] == [
        ("Cells", 1, 1, 5),
        ("Cell Membrane", 2, 2, 5),
        ("Genetics", 1, 5, 8),
    ]
    assert [s.ordinal for s in sections] == [0, 1, 2]


def test_generic_numbered_and_invalid_entries_are_dropped():
    raw = [
        outline("Contents", 1, 1),
        outline("1. Introduction", 1, 1),
        outline("Genetics", 1, 0),
        outline("Genetics", 1, 99),
        outline("Genetics", 0, 2),
        outline("Evolution", 1, 3),
    ]
    assert [s.title for s in build_sections(raw, 10, LIMITS)] == ["Evolution"]


def test_consecutive_duplicates_collapse_but_later_repeats_stay():
    collapsed = build_sections(
    [
        outline("Alpha", 1, 1),
        outline("Alpha", 1, 2),
        outline("Alpha", 1, 3),
        outline("Beta", 1, 4),
    ],
    6,
    LIMITS,
    )
    assert [(s.title, s.start_page, s.end_page) for s in collapsed] == [
        ("Alpha", 1, 4),
        ("Beta", 4, 6),
    ]
    repeated = build_sections(
        [outline("Alpha", 1, 1), outline("Beta", 1, 2), outline("Alpha", 1, 3)], 6, LIMITS
    )
    assert [s.title for s in repeated] == ["Alpha", "Beta", "Alpha"]


def test_unsorted_outline_is_ordered_by_page():
    raw = [outline("Beta", 1, 4), outline("Alpha", 1, 1)]
    assert [s.title for s in build_sections(raw, 6, LIMITS)] == ["Alpha", "Beta"]


def test_levels_above_the_limit_are_ignored():
    limits = StructureLimits(max_level=1)
    raw = [outline("Alpha", 1, 1), outline("Beta", 2, 2)]
    assert [s.title for s in build_sections(raw, 4, limits)] == ["Alpha"]


def test_too_many_sections_drops_the_deepest_level_first():
    limits = StructureLimits(max_level=2, max_sections=3)
    raw = [
        outline("Chapter Alpha", 1, 1),
        outline("Alpha One", 2, 2),
        outline("Alpha Two", 2, 3),
        outline("Alpha Three", 2, 4),
        outline("Chapter Beta", 1, 5),
        outline("Beta One", 2, 6),
    ]
    assert [s.title for s in build_sections(raw, 8, limits)] == ["Chapter Alpha", "Chapter Beta"]


def test_section_count_is_truncated_when_level_one_alone_is_too_many():
    limits = StructureLimits(max_sections=10)
    raw = [outline(f"Topic number {chr(97 + i)}", 1, i + 1) for i in range(12)]
    assert len(build_sections(raw, 20, limits)) == 10


# ---- Outline parsing ----


def test_outline_parser_skips_junk_entries():
    toc = [
        [1, "A title", 1],
        [1, "Negative page", -1],
        [1, "Past the end", 50],
        ["x", "Bad level", 2],
        [1, None, 2],
        [1, "Short entry"],
        [2, "Deep entry", 3],
    ]
    sections = sections_from_outline(toc, 10)
    assert [(s.title, s.level, s.page) for s in sections] == [
    ("A title", 1, 1),
    ("Deep entry", 2, 3),
    ]


# ---- Font rules (pure) ----


def body(page, block=0):
    return LineInfo(page, block, "x" * 300, 10.0, False)


def head(page, text, size=20.0, block=1, bold=False):
    return LineInfo(page, block, text, size, bold)


def test_size_headings_get_levels_by_size():
    lines = [
        head(1, "Cell Biology", 20.0), body(1),
        head(2, "Membranes", 16.0), body(2),
        head(3, "Genetics", 20.0), body(3),
    ]
    sections = sections_from_fonts(lines, 3, LIMITS)
    assert [(s.title, s.level, s.page) for s in sections] == [
        ("Cell Biology", 1, 1),
        ("Membranes", 2, 2),
        ("Genetics", 1, 3),
    ]


def test_lone_document_title_on_first_page_is_ignored():
    lines = [
        head(1, "Biology Grade Ten", 28.0), body(1),
        head(2, "Cells", 20.0), body(2),
        head(3, "Genetics", 20.0), body(3),
    ]
    sections = sections_from_fonts(lines, 3, LIMITS)
    assert [(s.title, s.level) for s in sections] == [("Cells", 1), ("Genetics", 1)]


def test_adjacent_heading_lines_in_one_block_are_joined():
    lines = [head(1, "Cell", 20.0), head(1, "Biology Basics", 20.0), body(1)]
    sections = sections_from_fonts(lines, 1, LIMITS)
    assert [s.title for s in sections] == ["Cell Biology Basics"]


def test_running_header_on_many_pages_is_ignored():
    lines = []
    for page in range(1, 11):
        lines += [head(page, "Biology Notes", 20.0), body(page)]
    lines.insert(5, head(3, "Genetics", 16.0))
    sections = sections_from_fonts(lines, 10, LIMITS)
    assert [(s.title, s.level) for s in sections] == [("Genetics", 1)]


def test_bold_body_size_lines_are_a_fallback():
    lines = [
        head(1, "Cell Biology", 10.0, bold=True), body(1), body(1),
        body(2), body(2),
        head(3, "Genetics", 10.0, bold=True), body(3), body(3),
    ]
    sections = sections_from_fonts(lines, 3, LIMITS)
    assert [(s.title, s.level) for s in sections] == [("Cell Biology", 1), ("Genetics", 1)]


def test_bold_is_ignored_when_most_text_is_bold():
    lines = [LineInfo(p, 0, "x" * 300, 10.0, True) for p in range(1, 5)]
    lines.append(head(2, "Looks Like Heading", 10.0, bold=True))
    assert sections_from_fonts(lines, 4, LIMITS) == []


def test_no_lines_gives_no_sections():
    assert sections_from_fonts([], 3, LIMITS) == []


# ---- Real PDFs ----


def write(tmp_path, data, name="doc.pdf"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def run(path, **overrides):
    return extract_structure(path, timeout_seconds=30, limits=StructureLimits(**overrides))


def test_pdf_outline_is_used_when_it_is_big_enough(tmp_path):
    data = make_structured_pdf(
        [(None, BODY)] * 4,
        toc=[[1, "Cells", 1], [2, "Membrane", 2], [1, "Genetics", 3], [1, "Evolution", 4]],
    )
    sections = run(write(tmp_path, data))
    assert [(s.title, s.level, s.start_page, s.end_page, s.method) for s in sections] == [
        ("Cells", 1, 1, 3, "outline"),
        ("Membrane", 2, 2, 3, "outline"),
        ("Genetics", 1, 3, 4, "outline"),
        ("Evolution", 1, 4, 4, "outline"),
    ]


def test_pdf_without_outline_uses_heading_fonts(tmp_path):
    data = make_structured_pdf(
        [("Cells", BODY), (None, BODY), ("Genetics", BODY), ("Evolution", BODY)]
    )
    sections = run(write(tmp_path, data))
    assert [(s.title, s.level, s.start_page, s.end_page, s.method) for s in sections] == [
        ("Cells", 1, 1, 3, "heading"),
        ("Genetics", 1, 3, 4, "heading"),
        ("Evolution", 1, 4, 4, "heading"),
    ]


def test_small_outline_falls_back_to_fonts_when_fonts_find_more(tmp_path):
    data = make_structured_pdf(
        [("Cells", BODY), ("Genetics", BODY), ("Evolution", BODY)],
        toc=[[1, "Only One", 1], [1, "Only Two", 2]],
    )
    sections = run(write(tmp_path, data))
    assert [s.title for s in sections] == ["Cells", "Genetics", "Evolution"]


def test_small_outline_is_kept_when_fonts_find_nothing(tmp_path):
    data = make_structured_pdf([(None, BODY), (None, BODY)], toc=[[1, "Only One", 1]])
    sections = run(write(tmp_path, data))
    assert [(s.title, s.method) for s in sections] == [("Only One", "outline")]


def test_bold_only_headings_in_a_real_pdf(tmp_path):
    data = make_structured_pdf(
        [("Cells", BODY), ("Genetics", BODY), ("Evolution", BODY), (None, BODY), (None, BODY)],
        heading_size=10,
        heading_font="hebo",
    )
    sections = run(write(tmp_path, data))
    assert [s.title for s in sections] == ["Cells", "Genetics", "Evolution"]


def test_uniform_and_blank_pdfs_have_no_sections(tmp_path):
    assert run(write(tmp_path, make_pdf([BODY, BODY]), "plain.pdf")) == []
    assert run(write(tmp_path, make_pdf(["", ""]), "blank.pdf")) == []


def test_structure_timeout(tmp_path):
    path = write(tmp_path, make_structured_pdf([("Cells", BODY)]))
    with pytest.raises(IngestionError) as caught:
        extract_structure(path, timeout_seconds=-1, limits=LIMITS)
    assert caught.value.code == "structure_timeout"
    assert caught.value.stage == "extracting_topics"


def test_password_protected_pdf_is_reported(tmp_path):
    try:
        data = make_encrypted_pdf()
    except Exception as exc:  # depends on the installed PyMuPDF build
        pytest.skip(f"Could not create an encrypted PDF: {exc}")
    with pytest.raises(IngestionError) as caught:
        run(write(tmp_path, data))
    assert caught.value.code == "password_protected"