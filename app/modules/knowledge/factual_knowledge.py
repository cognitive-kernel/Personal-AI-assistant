"""Compatibility module alias for Knowledge factual_knowledge."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.factual_knowledge")
_sys.modules[__name__] = _target
