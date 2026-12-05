"""Compatibility facade for Host Knowledge semantic-review composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.knowledge.semantic_review")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "factual_semantic_review", _implementation)
sys.modules[__name__] = _implementation
