"""Compatibility module alias for the Experience records implementation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.application.records")
_sys.modules[__name__] = _target
