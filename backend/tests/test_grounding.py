# backend/tests/test_grounding.py
"""Evidence, citation and faithfulness rules (pure functions)."""

from app.grounding.citations import verify_citations
from app.grounding.evidence import assess_evidence
from app.grounding.faithfulness import check_faithfulness
from app.grounding.text import content_tokens, split_sentences, word_tokens

SOURCES = {
    "S1": "Mitochondria produce energy for the cell.",
    "S2": "Photosynthesis uses sunlight to make sugar.",
}


# ---- evidence ----


def test_no_results_is_insufficient():
    result = assess_evidence([], min_score=0.3, min_hits=1)
    assert (result.sufficient, result.reason, result.top_score) == (False, "no_results", None)


def test_low_scores_are_insufficient():
    result = assess_evidence([0.2, 0.1], min_score=0.3, min_hits=1)
    assert (result.sufficient, result.reason, result.usable_hits) == (False, "low_similarity", 0)
    assert result.top_score == 0.2


def test_enough_scores_are_sufficient_and_min_hits_is_respected():
    assert assess_evidence([0.9, 0.4, 0.1], min_score=0.3, min_hits=2).sufficient is True
    assert assess_evidence([0.9, 0.4, 0.1], min_score=0.3, min_hits=3).sufficient is False


# ---- sentences ----


def test_markers_are_attached_in_either_position():
    sentences = split_sentences("Mitochondria make ATP [S1]. Chloroplasts make sugar. [S2][S3]")
    assert [(s.text, s.cited) for s in sentences] == [
        ("Mitochondria make ATP.", ("S1",)),
        ("Chloroplasts make sugar.", ("S2", "S3")),
    ]


def test_comma_lists_bullets_and_lines():
    sentences = split_sentences("- First fact here [S1, S2].\n* Second fact there [S2]")
    assert [s.cited for s in sentences] == [("S1", "S2"), ("S2",)]
    assert sentences[0].text == "First fact here."


def test_tokens_keep_sinhala_joiners_and_drop_stop_words():
    sinhala = "\u0dc1\u0dca\u200d\u0dbb\u0dd3"
    assert word_tokens(f"x {sinhala}.") == ["x", sinhala]
    assert content_tokens("The cells and the energy") == ["cell", "energy"]


# ---- citations ----


def test_valid_citations_pass():
    sentences = split_sentences("Mitochondria produce energy for the cell [S1].")
    report = verify_citations(sentences, SOURCES)
    assert report.ok and report.cited_ids == ("S1",)


def test_uncited_and_invalid_citations_fail():
    sentences = split_sentences("Mitochondria produce energy [S9]. Plants are green and tall.")
    report = verify_citations(sentences, SOURCES)
    assert report.invalid_ids == ("S9",)
    assert report.uncited_sentences == ("Plants are green and tall.",)
    assert report.ok is False


def test_answer_without_any_citation_fails():
    report = verify_citations(split_sentences("Mitochondria produce energy for the cell."), SOURCES)
    assert report.ok is False


def test_quotes_must_appear_in_the_cited_source():
    good = split_sentences('The text says "produce energy for the cell" [S1].')
    bad = split_sentences('The text says "make wine from grapes daily" [S1].')
    assert verify_citations(good, SOURCES).quotes_not_found == ()
    assert verify_citations(bad, SOURCES).quotes_not_found == ("make wine from grapes daily",)


# ---- faithfulness ----


def test_supported_sentence_passes():
    sentences = split_sentences("Mitochondria produce energy for the cell [S1].")
    report = check_faithfulness(sentences, SOURCES, min_support=0.6)
    assert report.ok and report.supported_ratio == 1.0 and report.checked == 1


def test_invented_claim_is_flagged():
    sentences = split_sentences("Mitochondria were discovered on Mars in 1950 [S1].")
    report = check_faithfulness(sentences, SOURCES, min_support=0.6)
    assert report.ok is False
    assert report.unsupported[0].support == 0.25
    assert report.supported_ratio == 0.0


def test_cited_source_is_the_one_checked():
    sentences = split_sentences("Photosynthesis uses sunlight to make sugar [S1].")
    assert check_faithfulness(sentences, SOURCES, min_support=0.6).ok is False


def test_uncited_sentence_is_checked_against_all_sources_and_short_ones_are_skipped():
    sentences = split_sentences("Photosynthesis uses sunlight to make sugar. Yes it is.")
    report = check_faithfulness(sentences, SOURCES, min_support=0.6)
    assert report.ok and report.checked == 1