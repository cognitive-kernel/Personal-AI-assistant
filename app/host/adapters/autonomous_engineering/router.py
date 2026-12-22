"""Host bootstrap for the Autonomous Engineering module router."""
from __future__ import annotations

import sys

from app.host.adapters.autonomous_engineering import routes as _host_routes
from app.host.adapters.autonomous_engineering import status_adapters as _status_ports
from app.modules.autonomous_engineering.api import host_adapter as _implementation

_implementation.configure_host_composition(
    setup_broker=_host_routes._setup_state_broker,
    broker_setup_error=_host_routes.BrokerSetupError,
    status_ports={
        "codex_status": _status_ports.collect_codex_status,
        "runner_status": _status_ports.collect_runner_status,
        "github_snapshot": _status_ports.collect_github_snapshot,
        "storage_pending_status": _status_ports.collect_storage_pending_status,
    },
)

sys.modules[__name__] = _implementation
