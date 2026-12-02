"""Compatibility alias for the Storage application backup scheduler."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module(".application.backup_scheduler", __package__)
_sys.modules[__name__] = _implementation
