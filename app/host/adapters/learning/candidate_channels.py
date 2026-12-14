"""Host compatibility alias for Learning's public candidate_channels API."""
import sys as _sys

from app.modules.learning.api import candidate_channels as _implementation

_sys.modules[__name__] = _implementation
