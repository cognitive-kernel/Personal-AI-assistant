"""Compatibility facade for Host Research task composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.research.tasks")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "research_tasks", _implementation)
sys.modules[__name__] = _implementation
