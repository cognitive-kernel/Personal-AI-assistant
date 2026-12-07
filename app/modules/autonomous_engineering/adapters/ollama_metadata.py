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


# The following metadata contract is duplicated intentionally. Autonomous
# Engineering must not import LLM Runtime's private implementation.
GIB = 1024 ** 3
MODEL_OVERHEAD_RATIO = 0.10
DEFAULT_MEMORY_RESERVE_RATIO = 0.15


def maximum_context_tokens(model_info: dict[str, Any], architecture: str | None) -> int:
    resolved_architecture = resolve_model_architecture(model_info, architecture)
    return model_info[f"{resolved_architecture}.context_length"]


def supports_tool_calling(capabilities: Any) -> bool:
    return isinstance(capabilities, list) and any(
        isinstance(value, str) and value.casefold() == "tools" for value in capabilities
    )


def select_context_window(
    *, model_info: dict[str, Any], architecture: str, model_weight_bytes: int,
    available_memory_bytes: int, requested_context_tokens: int | None = None,
    reserve_bytes: int | None = None, model_is_loaded: bool = False,
    running_context_tokens: int | None = None,
) -> dict[str, int | bool | None]:
    maximum = maximum_context_tokens(model_info, architecture)
    for name, value in (("model_weight_bytes", model_weight_bytes), ("available_memory_bytes", available_memory_bytes)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise OllamaModelMetadataError(f"{name} must be a positive integer.")
    if requested_context_tokens is not None and (
        isinstance(requested_context_tokens, bool) or not isinstance(requested_context_tokens, int)
        or requested_context_tokens <= 0
    ):
        raise OllamaModelMetadataError("Requested context must be a positive integer.")
    if not isinstance(model_is_loaded, bool):
        raise OllamaModelMetadataError("model_is_loaded must be a boolean.")
    if model_is_loaded and (
        isinstance(running_context_tokens, bool) or not isinstance(running_context_tokens, int)
        or running_context_tokens <= 0
    ):
        raise OllamaModelMetadataError("A loaded model must expose its current context length.")
    reserve = int(available_memory_bytes * DEFAULT_MEMORY_RESERVE_RATIO) if reserve_bytes is None else reserve_bytes
    if isinstance(reserve, bool) or not isinstance(reserve, int) or reserve < 0:
        raise OllamaModelMetadataError("reserve_bytes must be a non-negative integer.")
    prefix = f"{architecture}."
    dimensions = {}
    for key in ("block_count", "attention.key_length", "attention.value_length"):
        value = model_info.get(prefix + key)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise OllamaModelMetadataError(f"Required KV-cache metadata '{prefix + key}' is unavailable.")
        dimensions[key] = value
    kv_heads = model_info.get(prefix + "attention.head_count_kv")
    if isinstance(kv_heads, bool) or not isinstance(kv_heads, int) or kv_heads <= 0:
        kv_heads = model_info.get(prefix + "attention.head_count")
    if isinstance(kv_heads, bool) or not isinstance(kv_heads, int) or kv_heads <= 0:
        raise OllamaModelMetadataError("KV-cache head count is unavailable.")
    bytes_per_token = dimensions["block_count"] * kv_heads * (
        dimensions["attention.key_length"] + dimensions["attention.value_length"]
    ) * 4
    overhead = int(model_weight_bytes * MODEL_OVERHEAD_RATIO)
    if model_is_loaded:
        cache_budget = available_memory_bytes - reserve - overhead + bytes_per_token * int(running_context_tokens)
    else:
        cache_budget = available_memory_bytes - reserve - model_weight_bytes - overhead
    if cache_budget <= 0 or bytes_per_token <= 0:
        raise OllamaModelMetadataError("Available memory cannot provide a safe model context.")
    hardware_maximum = min(maximum, cache_budget // bytes_per_token)
    if hardware_maximum <= 0:
        raise OllamaModelMetadataError("Available memory cannot provide a positive context.")
    selected = min(requested_context_tokens or maximum, maximum, hardware_maximum)
    return {
        "maximum_context_tokens": maximum,
        "hardware_maximum_context_tokens": hardware_maximum,
        "requested_context_tokens": requested_context_tokens,
        "selected_context_tokens": selected,
        "kv_cache_bytes_per_token": bytes_per_token,
        "model_weight_bytes": model_weight_bytes,
        "available_memory_bytes": available_memory_bytes,
        "reserve_bytes": reserve,
        "overhead_bytes": overhead,
        "model_is_loaded": model_is_loaded,
        "running_context_tokens": running_context_tokens,
    }
