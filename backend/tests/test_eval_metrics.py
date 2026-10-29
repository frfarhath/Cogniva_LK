# backend/tests/test_eval_metrics.py
import math

import pytest

from app.evaluation.metrics import compute_metrics, mean_metrics


def test_metrics_for_a_late_hit():
    metrics = compute_metrics(["a", "b", "c"], {"b"}, [1, 2])
    assert metrics["mrr"] == 0.5
    assert (metrics["hit@1"], metrics["hit@2"]) == (0.0, 1.0)
    assert (metrics["recall@2"], metrics["precision@2"]) == (1.0, 0.5)
    assert metrics["ndcg@2"] == pytest.approx(1 / math.log2(3))


def test_perfect_and_empty_rankings():
    assert compute_metrics(["a"], {"a"}, [1])["ndcg@1"] == 1.0
    empty = compute_metrics([], {"a"}, [3])
    assert empty["mrr"] == 0.0 and empty["precision@3"] == 0.0 and empty["recall@3"] == 0.0


def test_duplicates_collapse_and_recall_counts_all_relevant():
    metrics = compute_metrics(["a", "a", "b"], {"a", "b", "c"}, [2])
    assert metrics["recall@2"] == pytest.approx(2 / 3)
    assert metrics["precision@2"] == 1.0


def test_mean_metrics():
    assert mean_metrics([{"x": 1.0}, {"x": 0.0}]) == {"x": 0.5}
    assert mean_metrics([]) == {}