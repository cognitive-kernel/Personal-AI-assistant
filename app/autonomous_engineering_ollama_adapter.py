"""Compatibility alias for the host Autonomous Engineering ollama_adapter adapter."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.host.adapters.autonomous_engineering.ollama_adapter")
_sys.modules[__name__] = _implementation
