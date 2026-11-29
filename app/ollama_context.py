"""Compatibility exports; implementation is owned by the standalone ollama_context package."""
from ollama_context import (
    DEFAULT_MEMORY_RESERVE_RATIO, GIB, MODEL_OVERHEAD_RATIO,
    OllamaModelMetadataError, maximum_context_tokens,
    resolve_model_architecture, select_context_window, supports_tool_calling,
)
from ollama_context.cli import _main

__all__ = [
    "DEFAULT_MEMORY_RESERVE_RATIO", "GIB", "MODEL_OVERHEAD_RATIO",
    "OllamaModelMetadataError", "maximum_context_tokens",
    "resolve_model_architecture", "select_context_window", "supports_tool_calling",
]

if __name__ == "__main__":
    raise SystemExit(_main())
