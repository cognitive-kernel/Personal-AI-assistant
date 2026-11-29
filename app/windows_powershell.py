"""Compatibility alias for the portable Platform Adapters PowerShell module."""
import sys
from app.modules.platform_adapters import windows_powershell as _implementation
sys.modules[__name__] = _implementation
