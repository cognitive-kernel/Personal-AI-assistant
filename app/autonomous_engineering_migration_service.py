"""Compatibility alias for the optional Autonomous Engineering migration API."""
from importlib import import_module as _import_module
import sys as _sys

_prefix = f"{__package__}.modules.autonomous_engineering" if __package__ == "app" else __package__
_implementation = _import_module(f"{_prefix}.api.migration_service")
_sys.modules[__name__] = _implementation
