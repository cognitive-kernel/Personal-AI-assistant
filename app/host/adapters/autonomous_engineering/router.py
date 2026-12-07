"""Host bootstrap for the Autonomous Engineering module API."""
import sys as _sys

from app.modules.autonomous_engineering.api import host_adapter as _implementation

_implementation.configure_router()
_sys.modules[__name__] = _implementation
