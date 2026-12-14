"""Compatibility facade for Host Learning curriculum-evolution route composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.curriculum_evolution_routes")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "curriculum_evolution_routes", _implementation)
sys.modules[__name__] = _implementation
