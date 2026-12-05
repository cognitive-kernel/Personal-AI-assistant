"""Compatibility module alias for Knowledge pinned_http."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.adapters.pinned_http")
_sys.modules[__name__] = _target
