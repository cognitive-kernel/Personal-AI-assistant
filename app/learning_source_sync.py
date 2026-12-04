"""Compatibility facade for the Learning module's source-sync service."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.source_sync")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_source_sync", _implementation)
sys.modules[__name__] = _implementation
