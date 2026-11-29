"""Standalone Ollama model context selection and lifecycle utilities."""
from .context import (
    DEFAULT_MEMORY_RESERVE_RATIO, GIB, MODEL_OVERHEAD_RATIO,
    OllamaModelMetadataError, maximum_context_tokens,
    resolve_model_architecture, select_context_window, supports_tool_calling,
)
from .lifecycle import (
    OllamaTemporaryContextError,
    cleanup_temporary_context_model,
    temporary_context_model_name,
)
from .legacy_cleanup import (
    OllamaCleanupError,
    cleanup_legacy_context_variants,
)

__all__ = [
    "DEFAULT_MEMORY_RESERVE_RATIO", "GIB", "MODEL_OVERHEAD_RATIO",
    "OllamaModelMetadataError", "maximum_context_tokens",
    "resolve_model_architecture", "select_context_window", "supports_tool_calling",
    "OllamaTemporaryContextError", "cleanup_temporary_context_model",
    "temporary_context_model_name", "OllamaCleanupError",
    "cleanup_legacy_context_variants",
]
