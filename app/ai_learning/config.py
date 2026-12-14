"""Compatibility alias for portable AI Learning feature configuration."""
import sys
from app.modules.ai_learning import config as _implementation
sys.modules[__name__] = _implementation
