"""Compatibility alias for portable Autonomous Engineering readiness projection."""
import sys
from app.modules.autonomous_engineering import readiness as _implementation
sys.modules[__name__] = _implementation
