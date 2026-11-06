# backend/tests/test_similarity.py
"""Near-duplicate question detection (pure functions)."""

from app.grounding.similarity import is_near_duplicate, similarity


def test_identical_and_unrelated_questions():
    assert similarity("Which organelle makes energy?", "which ORGANELLE makes energy") == 1.0
    assert similarity("Which organelle makes energy?", "Name the capital of France") < 0.2


def test_a_light_rewording_is_a_near_duplicate():
    existing = ["Which organelle produces energy for the cell?"]
    assert is_near_duplicate("Which organelle produces the energy for the cell?", existing)


def test_questions_about_different_things_are_not_duplicates():
    existing = ["What does the nucleus do?"]
    assert not is_near_duplicate("What does the ribosome do?", existing)
    assert not is_near_duplicate("Why do plants need sunlight?", existing)


def test_empty_history_is_never_a_duplicate():
    assert not is_near_duplicate("Anything at all here?", [])
