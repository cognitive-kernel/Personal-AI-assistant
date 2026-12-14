"""Compatibility alias for portable Autonomous Engineering task lifecycle."""
import sys
from app.modules.autonomous_engineering import task_lifecycle as _implementation
sys.modules[__name__] = _implementation
