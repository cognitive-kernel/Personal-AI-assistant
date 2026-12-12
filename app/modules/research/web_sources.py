"""Compatibility module alias for Research web_sources."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.adapters.web_sources")
_sys.modules[__name__] = _target
