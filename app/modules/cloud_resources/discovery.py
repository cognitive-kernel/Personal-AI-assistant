"""Compatibility module alias for Cloud Resources discovery."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.application.discovery")
_sys.modules[__name__] = _target
