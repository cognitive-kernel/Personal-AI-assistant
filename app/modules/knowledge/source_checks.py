"""Compatibility module alias for Knowledge source_checks."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.application.source_checks")
_sys.modules[__name__] = _target
