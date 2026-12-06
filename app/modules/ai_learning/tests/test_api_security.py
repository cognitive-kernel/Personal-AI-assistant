from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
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
    app = FastAPI()
    app.include_router(routes.router)
    app.include_router(ui.router)
    client = TestClient(app, client=("127.0.0.1", 12345))

    status = client.get("/api/ai-learning/status")
    assert status.status_code == 200
    assert status.json()["enabled"] is True

    dashboard = client.get("/ai-learning")
    assert dashboard.status_code == 200
    assert "text/html" in dashboard.headers["content-type"]

    asset = client.get("/ai-learning-assets/app.js")
    assert asset.status_code == 200
    assert "javascript" in asset.headers["content-type"]
