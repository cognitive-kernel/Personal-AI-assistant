"""Portable LLM runtime metadata, URL policies, and context-selection primitives."""
from .ollama_context import OllamaModelMetadataError, maximum_context_tokens, resolve_model_architecture, select_context_window, supports_tool_calling
from .urls import ProviderURLValidationError, normalize_loopback_base_url, normalize_openai_base_url
from .transport import ProviderTransportError, request_json
from .memory import _dedicated_gpu_budget_gb, _model_memory_estimate, recommended_context_tokens
from .ollama import OllamaError, configure_runtime, health, list_models, model_details, model_identity, runtime_diagnostics, chat, embed

__all__ = [
    "OllamaModelMetadataError",
    "ProviderURLValidationError",
    "ProviderTransportError",
    "_dedicated_gpu_budget_gb",
    "_model_memory_estimate",
    "recommended_context_tokens",
    "maximum_context_tokens",
    "normalize_loopback_base_url",
    "normalize_openai_base_url",
    "request_json",
    "resolve_model_architecture",
    "select_context_window",
    "supports_tool_calling",
    "OllamaError", "configure_runtime", "health", "list_models", "model_details",
    "model_identity", "runtime_diagnostics", "chat", "embed",
]
