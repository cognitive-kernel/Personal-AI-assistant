"""Compatibility alias for the Experience module's independent consent store."""
import sys
from app.modules.experience import consent as _implementation

sys.modules[__name__] = _implementation
