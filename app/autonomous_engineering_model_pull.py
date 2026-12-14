"""Compatibility alias for the host Autonomous Engineering model_pull adapter."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.host.adapters.autonomous_engineering.model_pull")
_sys.modules[__name__] = _implementation
