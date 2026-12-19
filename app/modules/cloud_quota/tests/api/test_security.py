from __future__ import annotations

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from cloud_quota.api.security import require_loopback_client


def _request(
    *,
    client_host: str | None = "127.0.0.1",
    host: str = "127.0.0.1:8012",
    scheme: str = "http",
    headers: dict[str, str] | None = None,
) -> Request:
    values = {"host": host}
    values.update(headers or {})
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": scheme,
        "path": "/api/cloud-resources/kaggle-quota",
        "raw_path": b"/api/cloud-resources/kaggle-quota",
        "query_string": b"",
        "headers": [
            (key.lower().encode("latin-1"), value.encode("latin-1"))
            for key, value in values.items()
        ],
        "client": (client_host, 43210) if client_host is not None else None,
        "server": ("127.0.0.1", 8012),
    }
    return Request(scope)


def test_loopback_security_accepts_local_peer_and_local_host(monkeypatch):
    monkeypatch.delenv("CLOUD_QUOTA_API_TOKEN", raising=False)

    require_loopback_client(_request())
    require_loopback_client(_request(client_host="::1", host="[::1]:8012"))


@pytest.mark.parametrize("client_host", ["192.0.2.10", "2001:db8::10", "localhost"])
def test_loopback_security_rejects_non_loopback_or_unparseable_peer(client_host):
    with pytest.raises(HTTPException) as error:
        require_loopback_client(_request(client_host=client_host))
    assert error.value.status_code == 403


def test_loopback_security_rejects_missing_peer():
    with pytest.raises(HTTPException) as error:
        require_loopback_client(_request(client_host=None))
    assert error.value.status_code == 403


@pytest.mark.parametrize("host", ["example.test", "192.0.2.10:8012", "localhost.evil.test"])
def test_loopback_security_rejects_non_local_host_header(host):
    with pytest.raises(HTTPException) as error:
        require_loopback_client(_request(host=host))
    assert error.value.status_code == 403


def test_loopback_security_rejects_cross_origin_browser_request():
    with pytest.raises(HTTPException) as error:
        require_loopback_client(
            _request(headers={"origin": "https://attacker.example"})
        )
    assert error.value.status_code == 403


def test_loopback_security_requires_configured_bearer_token(monkeypatch):
    monkeypatch.setenv("CLOUD_QUOTA_API_TOKEN", "expected-secret")

    for authorization in (None, "Bearer wrong-secret"):
        headers = {} if authorization is None else {"authorization": authorization}
        with pytest.raises(HTTPException) as error:
            require_loopback_client(_request(headers=headers))
        assert error.value.status_code == 401

    require_loopback_client(
        _request(headers={"authorization": "Bearer expected-secret"})
    )


def test_loopback_security_rejects_malformed_local_host_header():
    with pytest.raises(HTTPException) as error:
        require_loopback_client(_request(host="localhost:invalid"))
    assert error.value.status_code == 403
