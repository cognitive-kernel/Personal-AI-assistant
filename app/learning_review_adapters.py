"""Compatibility facade for the Learning module's reviewer-provider API."""
from importlib import import_module
import sys

_implementation = import_module("app.modules.learning.infrastructure.review_adapters")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_review_adapters", _implementation)
sys.modules[__name__] = _implementation
