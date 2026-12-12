"""Compatibility alias to Learning's public curriculum task API."""
import sys as _sys
from .modules.learning.api import curriculum_tasks as _implementation
_sys.modules[__name__] = _implementation
