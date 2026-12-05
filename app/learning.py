"""Compatibility alias to the Host-composed, module-owned Learning service."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.host.adapters.learning.service")
_parent = _sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning", _implementation)
_sys.modules[__name__] = _implementation
