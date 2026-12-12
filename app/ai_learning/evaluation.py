"""Compatibility alias for portable AI Learning evaluation primitives."""
import sys
from app.modules.ai_learning import evaluation as _implementation
sys.modules[__name__] = _implementation
