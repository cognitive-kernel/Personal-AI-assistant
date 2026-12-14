"""Host compatibility alias for Learning's public candidates API."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module("app.modules.learning.api.candidates")
_sys.modules[__name__] = _target
