"""Backward-compatible facade for the Knowledge public package API."""
from app.modules.knowledge import (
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
