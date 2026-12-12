"""Compatibility alias for the portable Autonomous Engineering contracts."""
import sys
from app.modules.autonomous_engineering import contracts as _implementation
sys.modules[__name__] = _implementation
