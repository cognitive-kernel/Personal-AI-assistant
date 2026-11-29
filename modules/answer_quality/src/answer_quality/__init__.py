"""Standalone bilingual answer-quality benchmark and diagnostics package."""
from .dataset import DATASET_VERSION, DEFAULT_DATASET, load_cases
from .evaluation import evaluate_answer_surface, summarize_surface_results

__all__ = [
    "DATASET_VERSION", "DEFAULT_DATASET", "load_cases",
    "evaluate_answer_surface", "summarize_surface_results",
]
