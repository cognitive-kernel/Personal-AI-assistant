import pytest


fastapi = pytest.importorskip("fastapi")
from fastapi.routing import APIRoute

from engineering_module.api.routes import build_autonomous_engineering_router


class BrokerSetupError(RuntimeError):
    status_code = 503
    code = "BROKER_SETUP_FAILED"
    retryable = True
    safe_details = {}


def test_autonomous_engineering_routes_are_host_composed():
    router, exports = build_autonomous_engineering_router(
        resolve_dependency=lambda name: None,
        route_class=APIRoute,
        loopback_dependency=lambda: None,
        setup_broker=lambda: {"status": "ready"},
        broker_setup_error=BrokerSetupError,
    )
    paths = {route.path for route in router.routes}
    assert "/api/autonomous-engineering/status" in paths
    assert "/api/autonomous-engineering/broker/setup" in paths
    assert "/api/autonomous-engineering/dispatch" in paths
    assert "/api/autonomous-engineering/runs/{run_id}/logs" in paths
    assert "/api/autonomous-engineering/runs" in paths
    assert "DELETE" in next(route.methods for route in router.routes if route.path == "/api/autonomous-engineering/runs")
    assert "delete_all_autonomous_engineering_runs" in exports
    assert "autonomous_engineering_status" in exports
    assert "autonomous_engineering_setup_broker" in exports
