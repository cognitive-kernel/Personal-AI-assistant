"""Compatibility alias for the portable Sandbox runner."""
import sys
from app.modules.sandbox import runner as _implementation
sys.modules[__name__] = _implementation
