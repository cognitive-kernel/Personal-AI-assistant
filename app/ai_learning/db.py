"""Compatibility alias through the AI Learning package's public API."""
import sys

from app.modules.ai_learning import db as _implementation

sys.modules[__name__] = _implementation
