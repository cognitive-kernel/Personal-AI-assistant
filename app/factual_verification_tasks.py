"""Compatibility alias to Knowledge's versioned task execution API."""
import sys as _sys
from .modules.knowledge.api import task_execution as _implementation
_sys.modules[__name__] = _implementation
