"""Backward-compatible facade for the Quality public package API."""
from app.modules.quality import evaluate_answer_surface, normalize_text, summarize_surface_results

__all__ = ["evaluate_answer_surface", "normalize_text", "summarize_surface_results"]
