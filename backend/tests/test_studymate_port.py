# backend/tests/test_studymate_port.py
"""TOC separators and the question guards ported from StudyMate (pure functions)."""

import pytest

from app.grounding.boilerplate import is_boilerplate_chunk, is_metadata_question
from app.grounding.questions import QuestionDraft, validate_draft
from app.ingestion.toc import parse_toc_lines

SOURCE = "Mitochondria produce energy for the cell through cellular respiration."


def rows(lines):
    return [(e.title, e.level, e.printed_page) for e in parse_toc_lines(lines)]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("1 - Water Technology 5", [("Water Technology", 1, 5)]),
        ("1 \u2013 Water Technology 5", [("Water Technology", 1, 5)]),
        ("1.Water Technology 5", [("Water Technology", 1, 5)]),
        ("1.2.Clay Technology 20", [("Clay Technology", 2, 20)]),
        ("3-D Models 40", []),
        ("10-12 Years 5", []),
        ("1.5Litres 3", []),
    ],
)
def test_toc_number_separators(line, expected):
    assert rows([line]) == expected


def test_wrapped_row_with_a_spaced_dash_is_rejoined():
    assert rows(["1 - Water Technology", "5"]) == [("Water Technology", 1, 5)]


@pytest.mark.parametrize(
    "question",
    [
        "What is the ISBN of this book?",
        "On which page is the Kandyan Kingdom described?",
        "How many pages does the textbook have?",
        "Who published this textbook?",
        "What is the name of the book?",
        "What is the publication year?",
        "Which edition of the book is this?",
        "Who is the author of this textbook?",
    ],
)
def test_book_metadata_questions_are_flagged(question):
    assert is_metadata_question(question)


@pytest.mark.parametrize(
    "question",
    [
        "Who held royal authority in the Kandyan Kingdom?",
        "Why did the expedition cross the river?",
        "How did the pageant honour the king?",
        "Which pages of the Mahavamsa describe Dutugemunu?",
        "Explain the acknowledgement of the treaty by Britain.",
        "Who wrote the Mahavamsa?",
        "What does the author of the Mahavamsa describe?",
        "What is the tradition of reservoir building?",
    ],
)
def test_subject_questions_are_not_flagged(question):
    assert not is_metadata_question(question)


def test_validate_draft_rejects_metadata_before_grounding():
    draft = QuestionDraft(
        kind="short_answer",
        question="On which page is cellular respiration described?",
        options=(),
        correct_index=None,
        answer="Cellular respiration",
        explanation="Mitochondria produce energy for the cell through cellular respiration.",
    )
    assert validate_draft(draft, "S1", SOURCE, min_support=0.6) == "metadata_question"


def test_contents_page_is_boilerplate():
    page = "Contents\n1. Water Technology 1\n1.1 Clay Technology 2\n2. Kandyan Kingdom 3"
    assert is_boilerplate_chunk(page)
    wrapped = "Water Technology ........ 2\nClay Technology ........ 20\nKandyan Kingdom ..... 35"
    assert is_boilerplate_chunk(wrapped)


def test_front_matter_and_copyright_pages_are_boilerplate():
    assert is_boilerplate_chunk("Preface\nThis book was written for grade ten students.")
    assert is_boilerplate_chunk("Acknowledgements\nThanks to the writers.")
    assert is_boilerplate_chunk("First print 2023\nISBN 978-955-0000-00-0\nPrinted in Sri Lanka")
    assert is_boilerplate_chunk("All Rights Reserved\nEducational Publications Department")
    assert is_boilerplate_chunk("   \n  ")


def test_real_content_is_kept():
    body = (
        "The Kandyan Kingdom lasted until 1815. The kings built reservoirs and temples.\n"
        "The preface to the treaty was signed in 1815 by the chiefs.\n"
        "Introduction to irrigation: tanks stored water for the dry season."
    )
    assert not is_boilerplate_chunk(body)
    assert not is_boilerplate_chunk(SOURCE)


def test_a_short_numbered_list_ending_in_years_is_not_a_contents_page():
    page = (
        "The island saw many changes between the sixteenth and nineteenth centuries.\n"
        "Traders arrived on the coast and settlements grew around the ports.\n"
        "1. The Portuguese captured Colombo in 1597\n"
        "2. The Dutch took Galle in 1640\n"
        "3. The British signed the Kandyan Convention in 1815\n"
        "Historians still debate the causes of these shifts in power.\n"
        "Local rulers adapted their trade and defence policies in response."
    )
    assert not is_boilerplate_chunk(page)
