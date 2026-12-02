"""Compatibility alias for Learning's deterministic curriculum expansion catalog."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.modules.learning.domain.curricula_expansion")
_sys.modules[__name__] = _implementation
