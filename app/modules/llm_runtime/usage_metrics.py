"""Compatibility module alias for the LLM Runtime usage_metrics implementation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.application.usage_metrics")
_sys.modules[__name__] = _target
