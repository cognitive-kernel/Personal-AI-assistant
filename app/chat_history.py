"""Host compatibility alias for the public Chat history module."""
from __future__ import annotations

import sys

from .host.adapters import chat_history as _host_adapter
from .modules.chat import history as _implementation

# Expose Host startup configuration on the public module facade without
# importing Host code into the Chat package itself.
_implementation.configure = _host_adapter.configure
sys.modules[__name__] = _implementation
