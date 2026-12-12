"""Compatibility alias for portable Autonomous Engineering progress projection."""
import sys
from app.modules.autonomous_engineering import progress_projection as _implementation
sys.modules[__name__] = _implementation
