"""Legacy compatibility shim; Experience runtime composition lives in app.host.adapters."""
import sys

from .host.adapters import experience as _host_adapter
from .modules.experience import service as _implementation

sys.modules[__name__] = _implementation
