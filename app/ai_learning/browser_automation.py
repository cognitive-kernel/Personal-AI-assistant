"""Compatibility alias for the module-owned AI Learning browser worker."""
import sys

from app.modules.ai_learning import browser_automation as _implementation

sys.modules[__name__] = _implementation
