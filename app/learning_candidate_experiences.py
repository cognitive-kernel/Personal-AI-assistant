"""Compatibility facade for Host Learning candidate experiences orchestration."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.candidate_experiences")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_candidate_experiences", _implementation)
sys.modules[__name__] = _implementation
