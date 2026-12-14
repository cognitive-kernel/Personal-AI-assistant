"""Compatibility module alias for Cloud Resources cloud_resource_planner."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.cloud_resource_planner")
_sys.modules[__name__] = _target
