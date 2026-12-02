"""Compatibility module alias for Research plan_task."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.application.plan_task")
_sys.modules[__name__] = _target
