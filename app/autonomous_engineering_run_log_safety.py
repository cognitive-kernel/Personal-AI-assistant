"""Compatibility alias for portable Autonomous Engineering log-safety helpers."""
import sys
from app.modules.autonomous_engineering import run_log_safety as _implementation
sys.modules[__name__] = _implementation
