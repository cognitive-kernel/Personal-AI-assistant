"""Compatibility alias to the Task Runtime module's private leases implementation."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.modules.task_runtime.domain.leases")
_sys.modules[__name__] = _implementation
