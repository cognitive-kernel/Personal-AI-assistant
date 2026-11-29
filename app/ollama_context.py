"""Compatibility exports; implementation is owned by the standalone ollama_context package."""
from __future__ import annotations

import sys
from pathlib import Path

# When this compatibility file is executed directly, its directory would
# shadow the top-level package name and import this file recursively.
if __name__ == "__main__":
    _script_directory = str(Path(__file__).resolve().parent)
    sys.path[:] = [
        entry for entry in sys.path
        if str(Path(entry or ".").resolve()) != _script_directory
    ]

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
