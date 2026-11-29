"""Compatibility CLI and API shim for the standalone ollama_context package."""
from ollama_context.lifecycle import (
    OllamaTemporaryContextError, cleanup_temporary_context_model,
    temporary_context_model_name, main,
)

__all__ = [
    "OllamaTemporaryContextError", "cleanup_temporary_context_model",
    "temporary_context_model_name", "main",
]

if __name__ == "__main__":
    raise SystemExit(main())
