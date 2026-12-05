"""Compatibility alias for the Host-owned legacy schema migration coordinator."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.host.schema_registry")
_sys.modules[__name__] = _implementation
