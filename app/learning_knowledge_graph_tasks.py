"""Compatibility facade for Host Learning knowledge graph tasks composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.knowledge_graph_tasks")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_knowledge_graph_tasks", _implementation)
sys.modules[__name__] = _implementation
