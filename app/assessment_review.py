"""Compatibility alias for the Host-composed Learning assessment adapter."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.host.adapters.learning.assessment_review")
_sys.modules[__name__] = _implementation
