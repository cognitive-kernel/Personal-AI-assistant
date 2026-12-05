"""Compatibility facade for Learning-owned candidate failure policy."""
from importlib import import_module
import sys

_implementation = import_module("app.modules.learning.application.candidate_failures")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_candidate_experiences", _implementation)
sys.modules[__name__] = _implementation
