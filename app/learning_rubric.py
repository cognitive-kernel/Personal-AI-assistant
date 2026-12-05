"""Compatibility alias for the portable Learning rubric module."""
import sys
from app.modules.learning import rubric as _implementation
sys.modules[__name__] = _implementation
