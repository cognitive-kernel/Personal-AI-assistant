"""Portable LLM runtime metadata and context-selection primitives."""
from .ollama_context import OllamaModelMetadataError, maximum_context_tokens, resolve_model_architecture, select_context_window, supports_tool_calling

__all__ = ["OllamaModelMetadataError", "maximum_context_tokens", "resolve_model_architecture", "select_context_window", "supports_tool_calling"]
