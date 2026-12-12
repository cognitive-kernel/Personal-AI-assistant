"""Compatibility alias for AI Learning's module-owned pinned HTTP transport."""
import sys

from app.modules.ai_learning import network as _implementation

sys.modules[__name__] = _implementation
