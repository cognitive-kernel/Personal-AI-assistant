"""Compatibility module alias for Quality learning_quality."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.learning_quality")
_sys.modules[__name__] = _target
