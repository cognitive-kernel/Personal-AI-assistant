"""Compatibility alias for portable Autonomous Engineering run diagnostics."""
import sys
from app.modules.autonomous_engineering import run_diagnostics as _implementation
sys.modules[__name__] = _implementation
