"""Compatibility facade for Host Learning learning tasks composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.learning_tasks")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_tasks", _implementation)
sys.modules[__name__] = _implementation
