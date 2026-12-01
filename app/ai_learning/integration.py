"""Compatibility alias for the module-owned AI Learning chat-context adapter."""
import sys

from app.modules.ai_learning import integration as _implementation

sys.modules[__name__] = _implementation
