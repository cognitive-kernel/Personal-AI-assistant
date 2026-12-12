"""Compatibility alias for the module-owned broker setup service."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module("app.modules.autonomous_engineering.infrastructure.broker_setup")
_sys.modules[__name__] = _target
