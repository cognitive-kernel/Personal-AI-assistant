"""Portable AI-learning evaluation primitives."""
from .config import database_path, is_enabled, retrieval_is_enabled
from . import db
from .evaluation import (
    evaluate_answer, evaluate_dataset, evaluate_language_adherence,
    evaluate_retrieval_case, normalize_text,
)

__all__ = [
    "evaluate_answer", "evaluate_dataset", "evaluate_language_adherence",
    "evaluate_retrieval_case", "normalize_text", "database_path", "is_enabled", "retrieval_is_enabled", "db",
]