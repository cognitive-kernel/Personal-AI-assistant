"""Host compatibility alias for Learning's public recommendations API."""
import sys as _sys

from app.modules.learning.api import recommendations as _implementation

_sys.modules[__name__] = _implementation
