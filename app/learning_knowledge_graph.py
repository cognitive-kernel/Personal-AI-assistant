"""Compatibility facade for the Learning module's knowledge-graph service."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.knowledge_graph")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_knowledge_graph", _implementation)
sys.modules[__name__] = _implementation
