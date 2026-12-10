"""Compatibility alias to Learning's versioned task execution API."""
import sys as _sys
from .modules.learning.api import task_execution as _implementation
_sys.modules[__name__] = _implementation
