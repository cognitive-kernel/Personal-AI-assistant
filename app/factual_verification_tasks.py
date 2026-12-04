"""Compatibility facade for Host Knowledge verification tasks composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.knowledge.verification_tasks")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "factual_verification_tasks", _implementation)
sys.modules[__name__] = _implementation
