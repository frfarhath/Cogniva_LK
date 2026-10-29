# backend/app/grounding/questions.py
"""Checks for generated practice questions: shape, grounding of the answer, and duplicates.

Grounding reuses the lexical faithfulness check, so it carries the same limits: it catches
invented facts and off-topic text, not subtle falsehoods. Very short answers (fewer than three
content words, e.g. "Mitochondria") are too short to judge and pass that check; the cited
explanation is still checked.
"""

import hashlib
from dataclasses import dataclass

from app.grounding.faithfulness import check_faithfulness
from app.grounding.text import Sentence, split_sentences, word_tokens

KIND_MCQ = "mcq"
KIND_SHORT_ANSWER = "short_answer"
OPTION_COUNT = 4
MIN_QUESTION_CHARS = 10
MAX_QUESTION_CHARS = 500
MAX_OPTION_CHARS = 200
MAX_ANSWER_CHARS = 600

# Options whose meaning depends on their position are not allowed (we shuffle nothing).
_POSITIONAL = frozenset(
    {
        "all of the above",
        "none of the above",
        "all of these",
        "none of these",
        "both a and b",
        "a and b",
    }
)


@dataclass(frozen=True, slots=True)
class QuestionDraft:
    kind: str
    question: str
    options: tuple[str, ...]
    correct_index: int | None
    answer: str
    explanation: str


def fingerprint(question: str) -> str:
    """A stable key for duplicate detection: ignores case, punctuation and spacing."""
    normalized = " ".join(word_tokens(question))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _grounded(text: str, source_id: str, source_text: str, min_support: float) -> bool:
    sentences = [Sentence(part.text, (source_id,)) for part in split_sentences(text)]
    report = check_faithfulness(sentences, {source_id: source_text}, min_support=min_support)
    return report.ok


def validate_draft(
    draft: QuestionDraft, source_id: str, source_text: str, *, min_support: float
) -> str | None:
    """None when the draft is acceptable, otherwise a short stable rejection code."""
    question = draft.question.strip()
    if not MIN_QUESTION_CHARS <= len(question) <= MAX_QUESTION_CHARS:
        return "bad_question"
    if len(word_tokens(question)) < 3:
        return "bad_question"
    if not draft.explanation.strip():
        return "missing_explanation"

    if draft.kind == KIND_MCQ:
        options = [option.strip() for option in draft.options]
        if len(options) != OPTION_COUNT:
            return "bad_options"
        if any(not option or len(option) > MAX_OPTION_CHARS for option in options):
            return "bad_options"
        keys = {" ".join(word_tokens(option)) for option in options}
        if len(keys) != OPTION_COUNT or "" in keys:
            return "duplicate_options"
        if keys & _POSITIONAL:
            return "positional_option"
        index = draft.correct_index
        if isinstance(index, bool) or not isinstance(index, int):
            return "bad_correct_index"
        if not 0 <= index < OPTION_COUNT:
            return "bad_correct_index"
        correct = options[index]
    elif draft.kind == KIND_SHORT_ANSWER:
        correct = draft.answer.strip()
        if not correct or len(correct) > MAX_ANSWER_CHARS:
            return "bad_answer"
    else:
        return "bad_kind"

    if not _grounded(correct, source_id, source_text, min_support):
        return "answer_not_grounded"
    if not _grounded(draft.explanation, source_id, source_text, min_support):
        return "explanation_not_grounded"
    return None