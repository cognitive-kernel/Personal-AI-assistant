"""Legacy compatibility alias; implementation is owned by Cloud Resources."""
import sys

from .host.adapters import cloud_resources as _host_adapter
from .modules.cloud_resources import discovery as _implementation

sys.modules[__name__] = _implementation
