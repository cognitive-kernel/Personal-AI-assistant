"""Compatibility alias for Learning domain evidence_gate."""
from importlib import import_module as _import_module
import sys as _sys

_prefix = f"{__package__}.modules.learning" if __package__ == "app" else __package__
_implementation = _import_module(f"{_prefix}.domain.evidence_gate")
_sys.modules[__name__] = _implementation
