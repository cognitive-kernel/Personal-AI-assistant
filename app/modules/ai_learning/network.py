"""Compatibility module alias for AI Learning network."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.adapters.network")
_sys.modules[__name__] = _target
