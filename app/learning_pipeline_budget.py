"""Compatibility alias for the Learning-owned pipeline budget policy."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.modules.learning.domain.pipeline_budget")
_sys.modules[__name__] = _implementation
