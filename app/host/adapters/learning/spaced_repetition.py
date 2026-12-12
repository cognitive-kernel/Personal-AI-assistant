"""Host compatibility alias for Learning's public spaced_repetition API."""
import sys as _sys

from app.modules.learning.api import spaced_repetition as _implementation

_sys.modules[__name__] = _implementation
