"""Compatibility facade for the module-owned Learning durable budget service."""
from importlib import import_module
import sys

_implementation = import_module("app.modules.learning.api.durable_budget")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_durable_budget", _implementation)
sys.modules[__name__] = _implementation
