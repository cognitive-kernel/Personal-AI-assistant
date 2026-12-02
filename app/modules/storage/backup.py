"""Compatibility alias for the Storage infrastructure backup engine."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module(".infrastructure.backup", __package__)
_sys.modules[__name__] = _implementation
