"""Compatibility facade for Host Learning capability-map composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.capabilities")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_capabilities", _implementation)
sys.modules[__name__] = _implementation
