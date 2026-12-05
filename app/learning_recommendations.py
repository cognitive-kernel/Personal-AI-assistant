"""Compatibility facade for Host Learning recommendations persistence adapter."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.recommendations")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_recommendations", _implementation)
sys.modules[__name__] = _implementation
