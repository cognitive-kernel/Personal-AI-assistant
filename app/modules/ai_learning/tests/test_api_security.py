from fastapi import HTTPException
from starlette.requests import Request

from ai_learning.api import routes, ui
from ai_learning.api.security import require_loopback_client


def _request(peer):
    return Request({
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": [],
        "client": peer,
        "server": ("127.0.0.1", 8000),
    })


def test_module_owned_security_accepts_ipv4_and_ipv6_loopback():
    require_loopback_client(_request(("127.0.0.1", 12345)))
    require_loopback_client(_request(("::1", 12345)))


def test_module_owned_security_rejects_remote_or_missing_peer():
    for peer in (("192.0.2.10", 12345), None, ("testclient", 12345)):
        try:
            require_loopback_client(_request(peer))
        except HTTPException as exc:
            assert exc.status_code == 403
        else:
            raise AssertionError(f"non-loopback peer was accepted: {peer!r}")


def test_module_api_and_ui_routers_enforce_their_own_security():
    assert any(
        getattr(item.dependency, "__module__", "") == "ai_learning.api.security"
        for item in routes.router.dependencies
    )
    assert any(
        getattr(item.dependency, "__module__", "") == "ai_learning.api.security"
        for item in ui.router.dependencies
    )


def test_module_routes_and_dashboard_run_without_host_composition(monkeypatch):
    monkeypatch.setenv("AI_LEARNING_ENABLED", "1")

    status = routes.status()
    assert status["enabled"] is True

    dashboard = ui.learning_dashboard()
    assert str(dashboard.path).endswith("index.html")
    assert dashboard.media_type == "text/html"

    asset = ui.learning_asset("app.js")
    assert str(asset.path).endswith("app.js")
    assert "javascript" in asset.media_type
