"""Compatibility alias for the AI Learning module-owned database."""
import sys
from app.modules.ai_learning.infrastructure.database import store as _implementation
sys.modules[__name__] = _implementation
