"""Compatibility alias for the module-owned AI Learning browser worker."""
import sys

# Ensure the module's settings and embedding ports are wired before use.
from . import service as _service_adapter

from app.modules.ai_learning import browser_automation as _implementation

sys.modules[__name__] = _implementation
