"""Compatibility alias for the portable Platform Adapters hardware module."""
import sys
from app.modules.platform_adapters import hardware as _implementation
sys.modules[__name__] = _implementation
