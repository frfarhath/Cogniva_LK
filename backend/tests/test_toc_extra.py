# backend/tests/test_toc_extra.py
"""TOC detection: row formats, false-positive headings and pages of entries that were not found."""

from app.ingestion.toc import detect_toc_sections, parse_toc_lines

TOC = ["Contents", "1. Water Technology 1", "1.1 Clay Technology 2", "2. Kandyan Kingdom 3"]


def rows(lines):
    return [(e.title, e.level, e.printed_page) for e in parse_toc_lines(lines)]


def test_unnumbered_dot_leader_rows_and_chapter_prefix_are_recognised():
    lines = [
        "Water Technology ........ 2",
        "Chapter 2 Kandyan Kingdom 35",
        "Unit 3: Trade and Ports \u2026\u2026 41",
        "Figure caption without a leader 7",
    ]
    assert rows(lines) == [
        ("Water Technology", 1, 2),
        ("Kandyan Kingdom", 1, 35),
        ("Trade and Ports", 1, 41),
    ]


def test_wrapped_rows_with_a_dot_leader_are_rejoined():
    assert rows(["Water Technology ......", "2"]) == [("Water Technology", 1, 2)]


def test_a_body_sentence_that_starts_with_a_title_is_not_the_heading():
    pages = [
        TOC,
        ["Water Technology is the study of water use", "text"],  # body text, not the heading
        ["Water Technology", "text"],
        ["Clay Technology", "text"],
        ["Kandyan Kingdom", "text"],
    ]
    assert detect_toc_sections(pages, min_entries=3) == [
        ("Water Technology", 1, 3),
        ("Clay Technology", 2, 4),
        ("Kandyan Kingdom", 1, 5),
    ]


def test_an_entry_that_is_not_found_stays_between_its_neighbours():
    pages = [TOC, ["Water Technology", "x"], ["unrelated"], ["Kandyan Kingdom", "x"]]
    result = detect_toc_sections(pages, min_entries=3)
    assert [page for _, _, page in result] == [2, 3, 4]
    assert [page for _, _, page in result] == sorted(page for _, _, page in result)


def test_a_heading_wrapped_over_three_lines_is_found():
    pages = [
        ["Contents", "1. Water and Soil Technology 1", "2. Clay 2", "3. Kandyan Kingdom 3"],
        ["Water and", "Soil", "Technology", "text"],
        ["Clay", "text"],
        ["Kandyan Kingdom", "text"],
    ]
    assert [(t, p) for t, _, p in detect_toc_sections(pages, min_entries=3)] == [
        ("Water and Soil Technology", 2),
        ("Clay", 3),
        ("Kandyan Kingdom", 4),
    ]
