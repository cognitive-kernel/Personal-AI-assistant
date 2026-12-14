import pytest
from knowledge.retrieval_evaluation import evaluate_ranked_queries, precision_at_k, recall_at_k, reciprocal_rank


def test_ranking_metrics():
    ranked = ["a", "b", "c", "d"]
    relevant = {"b", "d"}
    assert recall_at_k(ranked, relevant, k=2) == 0.5
    assert precision_at_k(ranked, relevant, k=4) == 0.5
    assert reciprocal_rank(ranked, relevant) == 0.5


@pytest.mark.parametrize("k", [0, -1, True, 1.5, "5"])
def test_invalid_k_is_rejected(k):
    with pytest.raises(ValueError, match="positive integer"):
        recall_at_k(["a"], {"a"}, k=k)


def test_ranked_query_evaluation():
    cases = [{"id": "q1", "query": "first", "query_variants": [], "relevant_slugs": ["a"]}]
    result = evaluate_ranked_queries(cases, lambda *_: [{"slug": "a"}], identifier=lambda item: item["slug"], k=5)
    assert result["query_count"] == 1
    assert result["recall_at_5"] == 1.0
