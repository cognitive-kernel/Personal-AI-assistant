"""Host adapter for Autonomous Engineering's portable route factory."""
from typing import Any, Callable

from app.modules.autonomous_engineering.infrastructure.broker_setup import BrokerSetupError


def _setup_state_broker():
    from app.modules.autonomous_engineering.infrastructure import broker_setup

    return broker_setup.setup_state_broker()
from app.modules.autonomous_engineering.api.routes import (
    build_autonomous_engineering_router as _build_autonomous_engineering_router,
)


def build_autonomous_engineering_router(
    *,
    resolve_dependency: Callable[[str], Any],
    route_class,
    loopback_dependency,
):
    return _build_autonomous_engineering_router(
        resolve_dependency=resolve_dependency,
        route_class=route_class,
        loopback_dependency=loopback_dependency,
        setup_broker=_setup_state_broker,
        broker_setup_error=BrokerSetupError,
    )


__all__ = ["build_autonomous_engineering_router"]
