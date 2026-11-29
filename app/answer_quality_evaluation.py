"""Compatibility exports; implementation is owned by the standalone answer_quality package."""
from answer_quality.evaluation import evaluate_answer_surface, normalize_text, summarize_surface_results

__all__ = ["evaluate_answer_surface", "normalize_text", "summarize_surface_results"]
