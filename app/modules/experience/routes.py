"""Compatibility module alias for the Experience routes implementation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.api.routes")
_sys.modules[__name__] = _target
