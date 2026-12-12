"""Host compatibility alias for the public Learning browser worker."""
import sys as _sys

from app.modules.learning.api import browser_learning as _implementation

_sys.modules[__name__] = _implementation
