"""Backward-compatible CLI and import shim for LLM Runtime context selection."""
from app.modules.llm_runtime import ollama_context as _implementation

OllamaModelMetadataError = _implementation.OllamaModelMetadataError
resolve_model_architecture = _implementation.resolve_model_architecture
maximum_context_tokens = _implementation.maximum_context_tokens
supports_tool_calling = _implementation.supports_tool_calling
select_context_window = _implementation.select_context_window

if __name__ == "__main__":
    raise SystemExit(_implementation._main())
