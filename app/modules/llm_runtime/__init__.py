"""Portable LLM runtime metadata, URL policies, and context-selection primitives."""
from .ollama_context import OllamaModelMetadataError, maximum_context_tokens, resolve_model_architecture, select_context_window, supports_tool_calling
from .urls import ProviderURLValidationError, normalize_loopback_base_url, normalize_openai_base_url
from .transport import ProviderTransportError, request_json

__all__ = [
    "OllamaModelMetadataError",
    "ProviderURLValidationError",
    "ProviderTransportError",
    "maximum_context_tokens",
    "normalize_loopback_base_url",
    "normalize_openai_base_url",
    "request_json",
    "resolve_model_architecture",
    "select_context_window",
    "supports_tool_calling",
]
