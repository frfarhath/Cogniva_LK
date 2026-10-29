# backend/tests/test_question_checks.py
"""Question validation rules (pure functions)."""

from dataclasses import replace

import pytest

from app.grounding.questions import QuestionDraft, fingerprint, validate_draft

SOURCE = "Mitochondria produce energy for the cell through cellular respiration."
EXPLANATION = "Mitochondria produce energy for the cell through cellular respiration."


def mcq(**overrides) -> QuestionDraft:
    draft = QuestionDraft(
        kind="mcq",
        question="Which organelle produces energy for the cell?",
        options=("Mitochondria", "Ribosome", "Nucleus", "Vacuole"),
        correct_index=0,
        answer="",
        explanation=EXPLANATION,
    )
    return replace(draft, **overrides)


def short(**overrides) -> QuestionDraft:
    draft = QuestionDraft(
        kind="short_answer",
        question="What process do mitochondria use to produce energy?",
        options=(),
        correct_index=None,
        answer="Cellular respiration",
        explanation=EXPLANATION,
    )
    return replace(draft, **overrides)


def check(draft: QuestionDraft) -> str | None:
    return validate_draft(draft, "S1", SOURCE, min_support=0.6)


def test_valid_drafts_pass():
    assert check(mcq()) is None
    assert check(short()) is None


@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        (mcq(question="Why?"), "bad_question"),
        (mcq(question="x" * 501), "bad_question"),
        (mcq(explanation="  "), "missing_explanation"),
        (mcq(options=("A one", "B two", "C three")), "bad_options"),
        (mcq(options=("Mitochondria", "", "Nucleus", "Vacuole")), "bad_options"),
        (mcq(options=("Nucleus", "nucleus.", "Ribosome", "Vacuole")), "duplicate_options"),
        (
            mcq(options=("Mitochondria", "Ribosome", "Nucleus", "All of the above")),
            "positional_option",
        ),
        (mcq(correct_index=4), "bad_correct_index"),
        (mcq(correct_index=-1), "bad_correct_index"),
        (mcq(correct_index=None), "bad_correct_index"),
        (
            mcq(options=("Mars has two moons orbiting quickly", "Ribosome", "Nucleus", "Vacuole")),
            "answer_not_grounded",
        ),
        (mcq(explanation="Mitochondria were discovered on Mars in 1950.")
         , "explanation_not_grounded"),
        (short(answer=""), "bad_answer"),
        (short(answer="Volcanic eruptions create molten lava flows"), "answer_not_grounded"),
        (mcq(kind="essay"), "bad_kind"),
    ],
)
def test_rejections_have_stable_codes(draft, reason):
    assert check(draft) == reason


def test_fingerprint_ignores_case_punctuation_and_spacing():
    first = fingerprint("Which organelle produces energy for the cell?")
    assert first == fingerprint("  which ORGANELLE produces energy for the cell")
    assert first != fingerprint("Which organelle stores genetic information?")
    assert len(first) == 64