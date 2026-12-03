"""Compatibility alias for Learning's module-owned oracle evaluation."""
import sys
from app.modules.learning.domain import oracle_evaluation as _implementation
sys.modules[__name__] = _implementation
