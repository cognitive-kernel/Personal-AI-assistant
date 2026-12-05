"""Autonomous Engineering's private Ollama metadata adapter.

This intentionally duplicates the tiny metadata contract it needs rather than
importing the LLM Runtime module. Cross-module imports are forbidden.
"""
from __future__ import annotations

from typing import Any


class OllamaModelMetadataError(ValueError):
    """Raised when Ollama model metadata is insufficient for safe operation."""


def resolve_model_architecture(model_info: dict[str, Any], architecture: str | None) -> str:
    if not isinstance(model_info, dict):
        raise OllamaModelMetadataError("Model architecture/context metadata is unavailable.")
    candidates: list[str] = []
    if isinstance(architecture, str) and architecture.strip():
        candidates.append(architecture.strip())
    declared = model_info.get("general.architecture")
    if isinstance(declared, str) and declared.strip() and declared.strip() not in candidates:
        candidates.append(declared.strip())
    for candidate in candidates:
        value = model_info.get(f"{candidate}.context_length")
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            return candidate
    raise OllamaModelMetadataError(
        "Model metadata does not expose a valid architecture-specific context_length."
    )
