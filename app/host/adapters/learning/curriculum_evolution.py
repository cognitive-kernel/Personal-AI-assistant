"""Host compatibility alias for Learning's public curriculum_evolution API."""
import sys as _sys

from app.modules.learning.api import curriculum_evolution as _implementation

_sys.modules[__name__] = _implementation
