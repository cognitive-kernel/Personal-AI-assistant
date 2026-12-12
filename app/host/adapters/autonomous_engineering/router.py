"""Host bootstrap for the Autonomous Engineering module router."""
from __future__ import annotations

import sys

from app.host.adapters.autonomous_engineering import routes as _host_routes
from app.modules.autonomous_engineering.api import host_adapter as _implementation

_implementation._setup_broker = _host_routes._setup_state_broker
_implementation._broker_setup_error = _host_routes.BrokerSetupError
_implementation.configure_router()

sys.modules[__name__] = _implementation
