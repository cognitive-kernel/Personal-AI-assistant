"""Compatibility alias for Task Runtime legacy_import."""
from importlib import import_module as _import_module
import sys as _sys

_target = "infrastructure.legacy_import"
_full_name = f"{__package__}.{_target}" if __package__ else _target
_implementation = _import_module(_full_name)
_sys.modules[__name__] = _implementation
