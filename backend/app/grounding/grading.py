# backend/app/grounding/grading.py
"""Deterministic grading of quiz answers.

Multiple choice is an exact index match. Short answers use word recall: the share of the
expected answer's content words that also appear in the response. This forgives word order,
case, punctuation and extra words, but it does not understand meaning (a response that lists
the right words in a wrong way can pass, and a correct paraphrase can fail). Treat the score as
a quick check, not a verdict; the UI should always show the expected answer and explanation.
"""

from dataclasses import dataclass

from app.grounding.text import content_tokens, word_tokens

SHORT_ANSWER_MIN_RECALL = 0.6


@dataclass(frozen=True, slots=True)
class Grade:
    correct: bool
    score: float  # 0.0 to 1.0


def grade_mcq(selected_index: int, correct_index: int | None) -> Grade:
    correct = correct_index is not None and selected_index == correct_index
    return Grade(correct, 1.0 if correct else 0.0)


def _tokens(text: str) -> set[str]:
    # Answers made only of stop words or tiny words ("It is X") still need some tokens.
    return set(content_tokens(text)) or set(word_tokens(text))


def grade_short_answer(
    response: str, expected: str, *, min_recall: float = SHORT_ANSWER_MIN_RECALL
) -> Grade:
    wanted = _tokens(expected)
    if not wanted:
        return Grade(False, 0.0)
    given = _tokens(response)
    recall = round(len(wanted & given) / len(wanted), 3)
    return Grade(recall >= min_recall, recall)
