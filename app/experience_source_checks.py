"""Legacy compatibility shim; Experience composition lives in app.host.adapters."""
import sys

from .host.adapters import experience_source_checks as _host_adapter
from .modules.experience import experience_source_checks as _implementation

sys.modules[__name__] = _implementation
