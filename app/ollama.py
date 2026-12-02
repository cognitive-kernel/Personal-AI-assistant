"""Compatibility shim for the module-owned LLM Runtime provider service."""
import sys

from .host.adapters import ollama as _host_adapter
from .modules.llm_runtime import ollama as _implementation

sys.modules[__name__] = _implementation
