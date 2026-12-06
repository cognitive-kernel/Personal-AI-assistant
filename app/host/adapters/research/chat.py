"""Compatibility alias to the Research-owned chat implementation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module("app.modules.research.application.chat")
_sys.modules[__name__] = _target
