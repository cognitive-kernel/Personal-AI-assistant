"""Host compatibility alias for Learning's public candidate lifecycle API."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module("app.modules.learning.api.candidate_lifecycle")
_sys.modules[__name__] = _target
