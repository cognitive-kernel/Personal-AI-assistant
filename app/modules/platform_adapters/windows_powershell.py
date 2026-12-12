"""Compatibility module alias for platform-adapters windows_powershell."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.adapters.windows_powershell" if "windows_powershell" != "database" else f"{__package__}.infrastructure.database")
_sys.modules[__name__] = _target
