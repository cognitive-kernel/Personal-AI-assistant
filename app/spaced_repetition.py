"""Compatibility facade for Host Learning spaced repetition persistence adapter."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.spaced_repetition")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "spaced_repetition", _implementation)
sys.modules[__name__] = _implementation
