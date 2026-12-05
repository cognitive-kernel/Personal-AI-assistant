"""Compatibility module alias for platform-adapters database infrastructure."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.infrastructure.database")
_sys.modules[__name__] = _target
