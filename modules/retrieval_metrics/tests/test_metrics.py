from __future__ import annotations

import pytest

from retrieval_metrics import (
    evaluate_ranked_queries, precision_at_k, recall_at_k, reciprocal_rank,
)


def test_basic_ranked_metrics():
    ranked = ["a", "b", "c", "d"]
    relevant = {"b", "d"}
    assert recall_at_k(ranked, relevant, k=2) == 0.5
    assert precision_at_k(ranked, relevant, k=2) == 0.5
    assert precision_at_k(ranked, relevant, k=4) == 0.5
    assert reciprocal_rank(ranked, relevant) == 0.5
    assert recall_at_k(ranked, {"missing"}, k=3) == 0.0
    assert reciprocal_rank(ranked, {"missing"}) == 0.0


@pytest.mark.parametrize("k", [0, -1, True, 1.5, "5"])
def test_metrics_reject_invalid_k(k):
    with pytest.raises(ValueError, match="positive integer"):
        recall_at_k(["a"], {"a"}, k=k)


def test_evaluate_ranked_queries_reports_macro_averages_and_ids():
    cases = [
        {"id": "q1", "language": "en", "query": "first", "query_variants": [], "relevant_ids": ["a"]},
        {"id": "q2", "language": "fa", "query": "second", "query_variants": ["دو"], "relevant_ids": ["c"]},
    ]

    def search(query, variants, limit):
        assert limit == 10
        return [{"slug": value} for value in (["b", "a"] if query == "first" else ["c"])]

    result = evaluate_ranked_queries(
        cases, search, identifier=lambda item: item["slug"], k=5
    )
    assert result["query_count"] == 2
    assert result["recall_at_5"] == 1.0
    assert result["precision_at_5"] == 0.2
    assert result["mrr"] == 0.75
    assert result["per_query"][0]["top_results"] == ["b", "a"]


def test_evaluation_rejects_missing_or_malformed_cases():
    with pytest.raises(ValueError, match="At least one"):
        evaluate_ranked_queries([], lambda *_: [])
    with pytest.raises(ValueError, match="no query"):
        evaluate_ranked_queries([{"relevant_ids": ["x"]}], lambda *_: [])
    with pytest.raises(ValueError, match="no relevant IDs"):
        evaluate_ranked_queries([{"query": "x", "relevant_ids": []}], lambda *_: [])
    with pytest.raises(ValueError, match="query variants"):
        evaluate_ranked_queries([{"query": "x", "relevant_ids": ["x"], "query_variants": [1]}], lambda *_: [])
