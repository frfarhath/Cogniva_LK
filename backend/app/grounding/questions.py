# backend/app/grounding/questions.py
"""Checks for generated questions: shape, grounding of the answer, no visuals, and duplicates."""

import hashlib
from dataclasses import dataclass

from app.grounding.boilerplate import is_metadata_question, refers_to_visual
from app.grounding.faithfulness import check_faithfulness
from app.grounding.text import Sentence, split_sentences, word_tokens

KIND_MCQ = "mcq"
KIND_SHORT_ANSWER = "short_answer"
KIND_PRACTICE = "practice"  # open-ended study prompt: "Explain photosynthesis."
OPTION_COUNT = 4
MIN_QUESTION_CHARS = 10
MAX_QUESTION_CHARS = 500
MAX_OPTION_CHARS = 200
MAX_ANSWER_CHARS = 600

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
    normalized = " ".join(word_tokens(question))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _grounded(text: str, source_id: str, source_text: str, min_support: float) -> bool:
    sentences = [Sentence(part.text, (source_id,)) for part in split_sentences(text)]
    return check_faithfulness(sentences, {source_id: source_text}, min_support=min_support).ok


def validate_draft(
    draft: QuestionDraft, source_id: str, source_text: str, *, min_support: float
) -> str | None:
    """None when the draft is acceptable, otherwise a short stable rejection code."""
    question = draft.question.strip()
    if not MIN_QUESTION_CHARS <= len(question) <= MAX_QUESTION_CHARS:
        return "bad_question"
    if len(word_tokens(question)) < 3:
        return "bad_question"
    if is_metadata_question(question):
        return "metadata_question"
    # No images are stored, so a question must never depend on a figure or picture.
    if refers_to_visual(question) or refers_to_visual(draft.explanation):
        return "visual_question"
    if not draft.explanation.strip():
        return "missing_explanation"

    if draft.kind == KIND_MCQ:
        options = [option.strip() for option in draft.options]
        if len(options) != OPTION_COUNT:
            return "bad_options"
        if any(not option or len(option) > MAX_OPTION_CHARS for option in options):
            return "bad_options"
        if any(refers_to_visual(option) for option in options):
            return "visual_question"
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
    elif draft.kind in (KIND_SHORT_ANSWER, KIND_PRACTICE):
        correct = draft.answer.strip()
        if not correct or len(correct) > MAX_ANSWER_CHARS:
            return "bad_answer"
        if refers_to_visual(correct):
            return "visual_question"
    else:
        return "bad_kind"

    if not _grounded(correct, source_id, source_text, min_support):
        return "answer_not_grounded"
    if not _grounded(draft.explanation, source_id, source_text, min_support):
        return "explanation_not_grounded"
    return None
