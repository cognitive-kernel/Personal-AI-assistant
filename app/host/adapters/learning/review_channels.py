"""Host compatibility alias for Learning's module-owned review channels."""
import sys

from app.modules.learning.api import review_channels as _implementation

sys.modules[__name__] = _implementation
