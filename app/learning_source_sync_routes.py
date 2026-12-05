"""Compatibility facade for Host Learning source sync routes composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.source_sync_routes")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_source_sync_routes", _implementation)
sys.modules[__name__] = _implementation
