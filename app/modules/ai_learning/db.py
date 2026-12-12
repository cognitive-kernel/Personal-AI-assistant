"""Module-local compatibility alias for the AI Learning database store."""
import sys as _sys
from .infrastructure.database import store as _implementation

_sys.modules[__name__] = _implementation
