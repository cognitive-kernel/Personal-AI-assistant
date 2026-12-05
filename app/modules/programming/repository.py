"""Compatibility module alias for Programming repository."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.infrastructure.repository")
_sys.modules[__name__] = _target
