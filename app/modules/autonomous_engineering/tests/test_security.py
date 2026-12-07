from fastapi import HTTPException
from starlette.requests import Request

from app.modules.autonomous_engineering.api.security import require_loopback_client


def _request(client):
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/api/autonomous-engineering/status",
        "raw_path": b"/api/autonomous-engineering/status",
        "query_string": b"",
        "headers": [],
        "client": client,
        "server": ("127.0.0.1", 8080),
    })


def test_loopback_ipv4_client_is_allowed():
    assert require_loopback_client(_request(("127.0.0.1", 51000))) is None


def test_loopback_ipv6_client_is_allowed():
    assert require_loopback_client(_request(("::1", 51000))) is None


def test_non_loopback_client_is_rejected():
    try:
        require_loopback_client(_request(("192.0.2.10", 51000)))
    except HTTPException as exc:
        assert exc.status_code == 403
    else:
        raise AssertionError("Remote clients must be rejected.")


def test_missing_client_is_rejected():
    try:
        require_loopback_client(_request(None))
    except HTTPException as exc:
        assert exc.status_code == 403
    else:
        raise AssertionError("Requests without a client must be rejected.")
