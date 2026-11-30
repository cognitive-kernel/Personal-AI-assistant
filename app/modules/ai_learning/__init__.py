"""Portable AI-learning evaluation primitives."""
from .evaluation import (
    evaluate_answer, evaluate_dataset, evaluate_language_adherence,
    evaluate_retrieval_case, normalize_text,
)

__all__ = [
    "evaluate_answer", "evaluate_dataset", "evaluate_language_adherence",
    "evaluate_retrieval_case", "normalize_text",
]