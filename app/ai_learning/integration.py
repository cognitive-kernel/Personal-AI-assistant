"""Compatibility alias for the module-owned AI Learning chat-context adapter."""
import sys

# Ensure the module's settings and embedding ports are wired before use.
from . import service as _service_adapter

from app.modules.ai_learning import integration as _implementation

sys.modules[__name__] = _implementation
