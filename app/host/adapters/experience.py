"""Host compatibility alias for the public Experience service package."""
import sys

from ...modules.experience import service as _implementation

sys.modules["app.experience"] = _implementation
sys.modules[__name__] = _implementation
