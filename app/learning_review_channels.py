"""Compatibility facade for the Learning module's review-channel service."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.review_channels")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_review_channels", _implementation)
sys.modules[__name__] = _implementation
