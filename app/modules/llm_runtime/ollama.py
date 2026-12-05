"""Compatibility module alias for the LLM Runtime ollama implementation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.adapters.ollama")
_parent_name, _, _child_name = __name__.rpartition(".")
_parent = _sys.modules.get(_parent_name)
if _parent is not None:
    setattr(_parent, _child_name, _target)
_sys.modules[__name__] = _target
