"""Compatibility module alias for Sandbox runner."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.adapters.runner")
_sys.modules[__name__] = _target
