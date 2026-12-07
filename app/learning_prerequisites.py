"""Compatibility facade for the module-owned Learning prerequisite service."""
from importlib import import_module
import sys

_implementation = import_module("app.modules.learning.api.prerequisites")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_prerequisites", _implementation)
sys.modules[__name__] = _implementation
