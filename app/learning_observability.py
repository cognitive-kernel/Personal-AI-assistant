"""Compatibility facade for the Learning module's operational metrics."""
from importlib import import_module
import sys

_implementation = import_module("app.modules.learning.application.observability")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_observability", _implementation)
sys.modules[__name__] = _implementation
