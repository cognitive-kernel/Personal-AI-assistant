"""Compatibility alias for the module-owned Autonomous Engineering status service."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module(
    "app.modules.autonomous_engineering.application.ollama_status"
)
_sys.modules[__name__] = _implementation
