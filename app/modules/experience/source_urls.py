"""Compatibility module alias for the Experience source_urls implementation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.source_urls")
_sys.modules[__name__] = _target
