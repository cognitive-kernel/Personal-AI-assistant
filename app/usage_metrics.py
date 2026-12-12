"""Compatibility alias for the Host-composed LLM Runtime telemetry adapter."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.host.adapters.usage_metrics")
_parent = _sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "usage_metrics", _implementation)
_sys.modules[__name__] = _implementation
