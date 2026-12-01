"""Pure model memory estimation primitives; no Host or hardware probing."""
from __future__ import annotations

import math
from typing import Any

from .ollama_context import OllamaModelMetadataError, resolve_model_architecture


def _dedicated_gpu_budget_gb(hardware: dict[str, Any]) -> float | None:
    """Return measured dedicated VRAM; shared integrated-GPU RAM is not separate memory."""
    devices = hardware.get("gpu_devices")
    if not isinstance(devices, list) or len(devices) != 1:
        return None
    device = devices[0]
    if not isinstance(device, dict):
        return None
    device_type = str(device.get("device_type") or "").casefold()
    vendor = str(device.get("vendor") or "").casefold()
    name = str(device.get("name") or "").casefold()
    if "integrated" in device_type or (
        vendor == "intel" and any(token in name for token in ("uhd", "iris", "integrated"))
    ):
        return None
    free_mb = device.get("memory_free_mb")
    if (
        isinstance(free_mb, bool)
        or not isinstance(free_mb, (int, float))
        or not math.isfinite(free_mb)
        or free_mb <= 0
    ):
        return None
    return float(free_mb) / 1024


def _model_memory_estimate(
    model: str,
    model_info: dict[str, Any],
    details: dict[str, Any],
    weight_bytes: int | None,
    context_tokens: int | None = None,
) -> dict[str, Any] | None:
    """Build a conservative model-memory estimate from Ollama's measured metadata."""
    try:
        architecture = resolve_model_architecture(model_info, details.get("family"))
    except OllamaModelMetadataError:
        architecture = str(details.get("family") or "").strip()

    def metadata_number(suffix: str) -> int | None:
        preferred = f"{architecture}{suffix}" if architecture else None
        if preferred:
            value = model_info.get(preferred)
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                return value
            return None
        values = []
        for key, value in model_info.items():
            if not str(key).endswith(suffix):
                continue
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                values.append(value)
        # Without a family, accept only an unambiguous metadata dimension.
        return values[0] if values and len(set(values)) == 1 else None

    layers = metadata_number(".block_count")
    kv_heads = metadata_number(".attention.head_count_kv")
    if kv_heads is None:
        # Full attention heads are a conservative upper bound when KV-head count
        # is not published; do not infer a smaller grouped-query count.
        kv_heads = metadata_number(".attention.head_count")
    key_length = metadata_number(".attention.key_length")
    value_length = metadata_number(".attention.value_length")
    if not all((layers, kv_heads, key_length, value_length)):
        return None

    if isinstance(weight_bytes, bool) or not isinstance(weight_bytes, int) or weight_bytes <= 0:
        return None

    weights_gib = weight_bytes / (1024 ** 3)
    dimensions_per_token = layers * kv_heads * (key_length + value_length)
    # KV-cache dtype is not exposed consistently by Ollama. Budget at 4 bytes
    # per element (FP32 upper bound) rather than assuming the smaller FP16 cache.
    cache_bytes_upper_bound = dimensions_per_token * 4
    cache_bytes_fp16 = dimensions_per_token * 2
    estimate: dict[str, Any] = {
        "weight_size_bytes": weight_bytes,
        "weights_gib": weights_gib,
        "overhead_gib": max(0.5, weights_gib * 0.10),
        "kv_cache_bytes_per_token": cache_bytes_upper_bound,
        "kv_cache_bytes_per_token_upper_bound": cache_bytes_upper_bound,
        "kv_cache_bytes_per_token_fp16": cache_bytes_fp16,
        "kv_cache_dtype": "unknown; FP32 upper bound used for safe budgeting",
    }
    effective_context = (
        context_tokens
        if isinstance(context_tokens, int) and not isinstance(context_tokens, bool) and context_tokens > 0
        else None
    )
    estimate["context_tokens"] = effective_context
    if effective_context is not None:
        cache_upper_gib = cache_bytes_upper_bound * effective_context / (1024 ** 3)
        cache_fp16_gib = cache_bytes_fp16 * effective_context / (1024 ** 3)
        estimate["kv_cache_gib_upper_bound"] = cache_upper_gib
        estimate["total_ram_gib_upper_bound"] = weights_gib + cache_upper_gib + estimate["overhead_gib"]
        # Keep the existing FP16 display fields for clients that still consume them.
        estimate["kv_cache_gib_float16"] = cache_fp16_gib
        estimate["total_ram_gib_float16"] = weights_gib + cache_fp16_gib + estimate["overhead_gib"]
        estimate["full_gpu_vram_gib_float16"] = estimate["total_ram_gib_float16"]
    return estimate
