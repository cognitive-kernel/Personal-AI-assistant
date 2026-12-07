from __future__ import annotations

import json
from types import SimpleNamespace

from app.modules.learning.infrastructure import sandbox_client


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit):
        return json.dumps(self.payload).encode("utf-8")


def test_sandbox_status_accepts_only_versioned_valid_response(monkeypatch):
    monkeypatch.setattr(sandbox_client, "_origin", lambda: "http://127.0.0.1:8000")
    monkeypatch.setattr(
        sandbox_client,
        "build_opener",
        lambda *_args: SimpleNamespace(
            open=lambda request, timeout: _Response({
                "contract_version": 1,
                "consent": {"enabled": True},
                "runtime_configured": True,
                "execution_enabled": True,
            })
        ),
    )
    assert sandbox_client.execution_status() == {
        "available": True,
        "consent_enabled": True,
        "runtime_configured": True,
        "execution_enabled": True,
    }


def test_sandbox_status_degrades_closed_when_service_is_unavailable(monkeypatch):
    monkeypatch.setattr(sandbox_client, "_origin", lambda: None)
    assert sandbox_client.execution_status() == {
        "available": False,
        "consent_enabled": False,
        "runtime_configured": False,
        "execution_enabled": False,
    }


def test_sandbox_status_rejects_inconsistent_or_unversioned_response(monkeypatch):
    monkeypatch.setattr(sandbox_client, "_origin", lambda: "http://127.0.0.1:8000")
    monkeypatch.setattr(
        sandbox_client,
        "build_opener",
        lambda *_args: SimpleNamespace(
            open=lambda request, timeout: _Response({
                "contract_version": 1,
                "consent": {"enabled": True},
                "runtime_configured": False,
                "execution_enabled": True,
            })
        ),
    )
    assert sandbox_client.execution_status()["available"] is False
    assert sandbox_client.execution_status()["execution_enabled"] is False


def test_execute_test_returns_immediately_when_task_runtime_is_not_configured(monkeypatch):
    from app.modules.learning.infrastructure import task_runtime_client

    monkeypatch.setattr(task_runtime_client, "is_configured", lambda: False)
    result = sandbox_client.execute_test(
        "print('not queued')",
        request_id="8a1f3e2a-1f3d-4b7e-9d11-2d2e2fba7c88",
        context=SimpleNamespace(checkpoint=lambda _value: None, control_status=lambda: "running"),
    )
    assert result["execution_status"] == "unavailable"
    assert "Task Runtime" in result["reason"]
