"""Compatibility alias for the Sandbox module's independent consent store."""
import sys
from app.modules.sandbox import consent as _implementation

sys.modules[__name__] = _implementation
