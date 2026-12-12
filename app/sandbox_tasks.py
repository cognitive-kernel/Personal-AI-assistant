"""Compatibility alias to the Sandbox module's task API."""
import sys as _sys
from .modules import sandbox as _implementation
_sys.modules[__name__] = _implementation
