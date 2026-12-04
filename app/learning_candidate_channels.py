"""Compatibility facade for Host Learning candidate-channel ledger adapter."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.learning.candidate_channels")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "learning_candidate_channels", _implementation)
sys.modules[__name__] = _implementation
