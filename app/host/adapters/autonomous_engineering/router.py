"""Host bootstrap for the Autonomous Engineering module router."""
from __future__ import annotations

import sys

from app.host.adapters.autonomous_engineering import routes as _host_routes
from app.modules.autonomous_engineering.api import host_adapter as _implementation
from app.host.adapters.autonomous_engineering import status_adapters as _status_ports

_implementation._setup_broker = _host_routes._setup_state_broker
_implementation._broker_setup_error = _host_routes.BrokerSetupError
_implementation.configure_status_ports(
    codex_status=_status_ports.collect_codex_status,
    runner_status=_status_ports.collect_runner_status,
    github_snapshot=_status_ports.collect_github_snapshot,
    storage_pending_status=_status_ports.collect_storage_pending_status,
)
_implementation.configure_router()

sys.modules[__name__] = _implementation
