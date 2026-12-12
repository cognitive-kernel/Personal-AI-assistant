"""Ollama-specific status adapter for Autonomous Engineering."""

from __future__ import annotations

import urllib.request

import psutil

from app import autonomous_engineering_services as _services
from app import ollama as _ollama
from app import ollama_context as _ollama_context


def collect_ollama_status(
    model: str,
    *,
    is_codex_context_variant,
    allow_live_tool_probe: bool,
) -> dict:
    """Collect model readiness without duplicating metadata or inference calls."""
    def recommended_context(
        selected_model: str,
        model_info: dict,
        details: dict,
        model_entry: dict,
    ):
        # Reuse /api/show and /api/tags data already fetched by ollama_status.
        # model_details() repeats both requests and adds a separate /api/ps call.
        running_payload = _ollama._request("/api/ps", timeout=4)
        running = running_payload.get("models", []) if isinstance(running_payload, dict) else []
        running_entry = _ollama._find_running_model_entry(running, selected_model)
        architecture = _ollama_context.resolve_model_architecture(model_info, details.get("family"))
        weight_bytes = model_entry.get("size")
        if type(weight_bytes) is not int or weight_bytes <= 0:
            return "weight_metadata"
        running_context = running_entry.get("context_length") if running_entry is not None else None
        if running_entry is not None and (type(running_context) is not int or running_context <= 0):
            return "resident_context"
        available_bytes = psutil.virtual_memory().available
        if available_bytes <= 0:
            return None
        try:
            selection = _ollama_context.select_context_window(
                model_info=model_info,
                architecture=architecture,
                model_weight_bytes=weight_bytes,
                available_memory_bytes=available_bytes,
                model_is_loaded=running_entry is not None,
                running_context_tokens=running_context,
            )
        except _ollama_context.OllamaModelMetadataError:
            return None
        return selection["selected_context_tokens"]

    def tool_probe(payload: dict):
        try:
            running = _ollama._request("/api/ps", timeout=4).get("models", [])
            if isinstance(running, list) and _ollama._find_running_model_entry(
                running, str(payload.get("model") or "")
            ) is None:
                payload["keep_alive"] = "0"
        except Exception:
            # Unknown residency is not permission to unload a model.
            pass
        return _ollama._request("/api/chat", payload, timeout=45)

    return _services.ollama_status(
        model,
        build_opener=urllib.request.build_opener,
        maximum_context_fn=_ollama_context.maximum_context_tokens,
        supports_tool_calling_fn=_ollama_context.supports_tool_calling,
        is_context_variant=is_codex_context_variant,
        recommended_context_details_fn=recommended_context,
        tool_probe_fn=tool_probe,
        allow_live_tool_probe=allow_live_tool_probe,
    )
