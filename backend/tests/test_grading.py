# backend/tests/test_grading.py
"""Quiz grading and the rate limiter (pure functions)."""

import pytest

from app.core.ratelimit import SlidingWindowLimiter
from app.grounding.grading import grade_mcq, grade_short_answer


def test_mcq_is_an_exact_index_match():
    right = grade_mcq(2, 2)
    assert (right.correct, right.score) == (True, 1.0)
    wrong = grade_mcq(1, 2)
    assert (wrong.correct, wrong.score) == (False, 0.0)
    assert grade_mcq(0, None).correct is False


@pytest.mark.parametrize(
    ("response", "correct", "score"),
    [
        ("Cellular respiration", True, 1.0),
        ("the CELLULAR respiration process!", True, 1.0),
        ("respiration", False, 0.5),
        ("volcanic eruption", False, 0.0),
        ("", False, 0.0),
    ],
)
def test_short_answer_uses_word_recall(response, correct, score):
    grade = grade_short_answer(response, "Cellular respiration")
    assert (grade.correct, grade.score) == (correct, score)


def test_single_word_and_stop_word_answers_still_work():
    assert grade_short_answer("mitochondria", "Mitochondria").correct is True
    assert grade_short_answer("It is", "It is").correct is True  # only stop words: raw words used
    assert grade_short_answer("anything", "").correct is False


def test_limiter_blocks_then_frees_slots():
    now = [0.0]
    limiter = SlidingWindowLimiter(clock=lambda: now[0])
    assert limiter.hit("a", limit=2, window_seconds=60) is None
    assert limiter.hit("a", limit=2, window_seconds=60) is None
    wait = limiter.hit("a", limit=2, window_seconds=60)
    assert wait is not None and wait == pytest.approx(60.0)
    assert limiter.hit("b", limit=2, window_seconds=60) is None  # other keys are independent
    now[0] = 61.0
    assert limiter.hit("a", limit=2, window_seconds=60) is None


def test_limit_zero_disables_limiting():
    limiter = SlidingWindowLimiter()
    assert all(limiter.hit("a", limit=0, window_seconds=60) is None for _ in range(100))
