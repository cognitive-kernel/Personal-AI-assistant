"""Compatibility CLI and API shim for legacy Ollama context alias cleanup."""
from ollama_context.legacy_cleanup import (
    OllamaCleanupError, cleanup_legacy_context_variants, main,
)

__all__ = ["OllamaCleanupError", "cleanup_legacy_context_variants", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
