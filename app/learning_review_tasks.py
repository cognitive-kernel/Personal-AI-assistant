"""Compatibility alias to Learning's public review task API."""
import sys as _sys
from .modules.learning.api import review_tasks as _implementation
_sys.modules[__name__] = _implementation
