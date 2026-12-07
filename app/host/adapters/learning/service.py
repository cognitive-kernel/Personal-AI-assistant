"""Host compatibility alias for the public Learning module service."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module("app.modules.learning.api.learning_service")
_sys.modules[__name__] = _target
