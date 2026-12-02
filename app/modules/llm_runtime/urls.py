"""Compatibility module alias for the LLM Runtime urls implementation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.urls")
_sys.modules[__name__] = _target
