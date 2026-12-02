"""Compatibility module alias for Knowledge semantic_review."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.semantic_review")
_sys.modules[__name__] = _target
