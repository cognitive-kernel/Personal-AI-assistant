"""Compatibility alias for portable Autonomous Engineering task ownership."""
import sys
from app.modules.autonomous_engineering import task_owner as _implementation
sys.modules[__name__] = _implementation
