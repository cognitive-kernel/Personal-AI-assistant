"""Host bootstrap for the Autonomous Engineering module API."""
import sys as _sys

from app.task_routes import require_loopback_client
from app.modules.autonomous_engineering.api import host_adapter as _implementation

_implementation.configure_router(require_loopback_client)
_sys.modules[__name__] = _implementation
