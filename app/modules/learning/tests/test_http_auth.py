from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from learning_module.infrastructure.http_auth import require_loopback_client


def test_learning_http_auth_accepts_loopback_clients():
    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))
    assert require_loopback_client(request) is None


def test_learning_http_auth_rejects_non_loopback_clients():
    request = SimpleNamespace(client=SimpleNamespace(host="192.0.2.10"))
    with pytest.raises(HTTPException) as exc:
        require_loopback_client(request)
    assert exc.value.status_code == 403


def test_learning_http_auth_rejects_missing_client():
    with pytest.raises(HTTPException) as exc:
        require_loopback_client(SimpleNamespace(client=None))
    assert exc.value.status_code == 403
