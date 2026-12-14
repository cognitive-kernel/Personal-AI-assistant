"""Legacy compatibility shim; runtime composition lives in app.host.adapters."""
import sys

from .host.adapters import self_improvement as _host_adapter
from .modules.self_improvement import service as _implementation

sys.modules[__name__] = _implementation
