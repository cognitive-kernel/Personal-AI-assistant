"""Compatibility facade for Host Learning prerequisites routes composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.prerequisites_routes")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_prerequisites_routes", _implementation)
sys.modules[__name__] = _implementation
