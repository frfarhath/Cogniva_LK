# backend/tests/test_text.py
"""Text normalization."""

from app.ingestion.text import normalize_text


def test_ligatures_and_nbsp_are_replaced():
    assert normalize_text("of\ufb01ce\u00a0plan") == "office plan"


def test_soft_hyphen_and_zero_width_space_removed():
    assert normalize_text("co\u00adoper\u200bate") == "cooperate"


def test_hyphenated_line_break_joined_only_before_lowercase():
    assert normalize_text("inter-\nnational") == "international"
    assert normalize_text("well-\nKnown") == "well-\nKnown"


def test_control_characters_removed_and_form_feed_becomes_newline():
    assert normalize_text("a\x00b") == "ab"
    assert normalize_text("a\x0cb") == "a\nb"


def test_whitespace_collapsed_but_paragraphs_kept():
    assert normalize_text("a   b\t\tc  \n\n\n\nd") == "a b c\n\nd"


def test_indentation_stripped():
    assert normalize_text("  one\n  two\n\n  three ") == "one\ntwo\n\nthree"


def test_blank_input_gives_empty_string():
    assert normalize_text("  \n  ") == ""


def test_joiners_used_by_indic_scripts_are_preserved():
    text = "\u0dc1\u0dca\u200d\u0dbb\u0dd3"  # Sinhala conjunct using ZWJ
    assert normalize_text(text) == text


def test_superscripts_are_not_flattened():
    assert normalize_text("x\u00b2 + y\u00b2") == "x\u00b2 + y\u00b2"