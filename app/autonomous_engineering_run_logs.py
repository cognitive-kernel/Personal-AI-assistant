"""Compatibility alias for portable Autonomous Engineering run-log projection."""
import sys
from app.modules.autonomous_engineering import run_logs as _implementation
sys.modules[__name__] = _implementation
