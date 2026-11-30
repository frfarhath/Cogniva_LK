# backend/tests/test_visual_guard.py
from app.grounding.boilerplate import is_figure_heavy_chunk, refers_to_visual
from app.grounding.questions import QuestionDraft, validate_draft

SOURCE = "Mitochondria produce energy for the cell through cellular respiration."


def test_visual_questions_are_detected():
    assert refers_to_visual("What do points D and E in the figure show?")
    assert refers_to_visual("Look at the diagram. Which part is labelled A?")
    assert refers_to_visual("What is shown in Figure 2.1?")
    assert not refers_to_visual("Explain how mitochondria produce energy.")
    assert not refers_to_visual("What is the image formed by a plane mirror?")


def test_figure_heavy_chunks():
    assert is_figure_heavy_chunk("See Figure 1.2 and Figure 1.3 for details.")
    assert not is_figure_heavy_chunk("Mitochondria produce energy.")


def test_practice_kind_is_valid_and_visual_is_rejected():
    ok = QuestionDraft("practice", "Explain how mitochondria produce energy.", (), None,
                       "Mitochondria produce energy for the cell through cellular respiration.",
                       "Mitochondria produce energy for the cell through cellular respiration.")
    assert validate_draft(ok, "S1", SOURCE, min_support=0.6) is None
    bad = QuestionDraft("practice", "Which part in the figure produces energy?", (), None,
                        ok.answer, ok.explanation)
    assert validate_draft(bad, "S1", SOURCE, min_support=0.6) == "visual_question"
