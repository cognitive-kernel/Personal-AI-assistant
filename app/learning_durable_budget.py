"""Compatibility facade for Host Learning durable budget persistence adapter."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.durable_budget")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_durable_budget", _implementation)
sys.modules[__name__] = _implementation
