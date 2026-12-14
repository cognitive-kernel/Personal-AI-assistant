"""Compatibility module alias for Knowledge claim_test_coverage."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.claim_test_coverage")
_sys.modules[__name__] = _target
