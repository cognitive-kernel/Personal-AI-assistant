"""Host bootstrap adapter; it supplies configuration values, never Host callbacks."""
from __future__ import annotations

from ...modules.llm_runtime import ollama as _implementation

_implementation.configure_runtime()
