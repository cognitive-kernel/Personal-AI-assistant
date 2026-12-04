"""Compatibility facade for Host Knowledge source checks composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.knowledge.source_checks")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "factual_source_checks", _implementation)
sys.modules[__name__] = _implementation
