"""Compatibility facade for Host Learning curriculum evolution persistence adapter."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.curriculum_evolution")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "curriculum_evolution", _implementation)
sys.modules[__name__] = _implementation
