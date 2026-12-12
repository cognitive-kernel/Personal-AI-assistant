"""Compatibility alias for the Learning module's built-in curriculum catalog."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.modules.learning.domain.curricula")
_sys.modules[__name__] = _implementation
