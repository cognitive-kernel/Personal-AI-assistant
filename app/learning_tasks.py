"""Compatibility alias to the Learning module's public task lifecycle API."""
import sys as _sys
from .modules.learning.api import task_lifecycle as _implementation

_sys.modules[__name__] = _implementation
