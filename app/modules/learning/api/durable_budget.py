"""Public API entrypoint for Learning's application.durable_budget implementation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__.rsplit('.api', 1)[0]}.application.durable_budget")
_sys.modules[__name__] = _target
