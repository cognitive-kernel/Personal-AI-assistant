"""Compatibility facade for Host Research chat composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.research.chat")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "chat_research", _implementation)
sys.modules[__name__] = _implementation
