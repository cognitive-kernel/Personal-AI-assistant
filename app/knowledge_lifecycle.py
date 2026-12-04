"""Compatibility facade for Host Knowledge lifecycle composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.knowledge.lifecycle")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "knowledge_lifecycle", _implementation)
sys.modules[__name__] = _implementation
