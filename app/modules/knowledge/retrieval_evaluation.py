"""Compatibility module alias for Knowledge retrieval_evaluation."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.retrieval_evaluation")
_sys.modules[__name__] = _target
