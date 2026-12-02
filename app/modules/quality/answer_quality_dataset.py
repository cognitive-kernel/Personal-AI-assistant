"""Compatibility module alias for Quality answer_quality_dataset."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.domain.answer_quality_dataset")
_sys.modules[__name__] = _target
