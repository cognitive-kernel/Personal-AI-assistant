"""Host compatibility alias for Learning's public source_sync API."""
import sys as _sys

from app.modules.learning.api import source_sync as _implementation

_sys.modules[__name__] = _implementation
