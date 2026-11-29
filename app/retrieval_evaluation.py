"""Compatibility exports; implementation is owned by retrieval_metrics."""
from retrieval_metrics import (
    evaluate_ranked_queries,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

__all__ = [
    "evaluate_ranked_queries",
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
]
