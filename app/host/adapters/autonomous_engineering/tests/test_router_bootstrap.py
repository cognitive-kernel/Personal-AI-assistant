import importlib


def test_host_router_is_only_a_bootstrap_for_module_owned_autonomous_engineering_api():
    module = importlib.import_module("app.host.adapters.autonomous_engineering.router")
    routes = {route.path for route in module.router.routes}
    assert "/api/autonomous-engineering/status" in routes
    assert "/api/autonomous-engineering/broker/setup" in routes
