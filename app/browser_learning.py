"""Compatibility facade for Host Learning browser learning orchestration."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.browser_learning")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "browser_learning", _implementation)
sys.modules[__name__] = _implementation
