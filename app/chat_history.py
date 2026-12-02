"""Compatibility alias for the Host-configured Chat history module."""
import sys

from .host.adapters import chat_history as _host_adapter
from .modules.chat import history as _implementation

sys.modules[__name__] = _implementation
