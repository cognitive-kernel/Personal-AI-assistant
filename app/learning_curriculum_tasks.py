"""Compatibility facade for Host Learning curriculum tasks orchestration."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.curriculum_tasks")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_curriculum_tasks", _implementation)
sys.modules[__name__] = _implementation
