"""Host bootstrap for the Autonomous Engineering module API."""
import sys as _sys

from app.host.adapters.autonomous_engineering import routes as _host_routes
from app.host.adapters.autonomous_engineering import status_adapters as _host_status_adapters
from app.modules.autonomous_engineering.api import host_adapter as _implementation

_implementation._setup_broker = _host_routes._setup_state_broker
_implementation._broker_setup_error = _host_routes.BrokerSetupError
_implementation._status_adapters = _host_status_adapters
_implementation.configure_router()
_sys.modules[__name__] = _implementation
