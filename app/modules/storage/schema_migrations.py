"""Compatibility alias for the Storage infrastructure migration engine."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module(".infrastructure.schema_migrations", __package__)
_sys.modules[__name__] = _implementation
