"""Compatibility facade for the Learning module's practical assessment service."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.practical")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_practical", _implementation)
sys.modules[__name__] = _implementation
