"""Compatibility facade for Host Learning prerequisites persistence adapter."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.prerequisites")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_prerequisites", _implementation)
sys.modules[__name__] = _implementation
