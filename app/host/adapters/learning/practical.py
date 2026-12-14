"""Host compatibility alias for Learning's public practical API."""
import sys as _sys

from app.modules.learning.api import practical as _implementation

_sys.modules[__name__] = _implementation
