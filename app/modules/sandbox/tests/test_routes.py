from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.sandbox.api.routes import create_router


def _app(captured):
    def queue_task(payload, priority, dedupe_key):
        captured["queued"] = (payload, priority, dedupe_key)
        return {"id": 8, "status": "queued"}

    app = FastAPI()
    app.include_router(create_router(
        get_consent=lambda: {"enabled": True},
        grant_consent=lambda: {"enabled": True},
        revoke_consent=lambda: {"enabled": False},
        is_configured=lambda: True,
        queue_task=queue_task,
        get_source_limit=lambda: 12000,
        require_client=lambda: None,
    ))
    return app


def test_sandbox_routes_use_injected_consent_and_queue_ports():
    captured = {}
    client = TestClient(_app(captured))
    consent = client.get("/api/sandbox/consent")
    granted = client.post("/api/sandbox/consent", json={"confirm": True})
    queued = client.post(
        "/api/sandbox/run",
        json={"source_code": "print('safe')", "request_id": "8a1f3e2a-1f3d-4b7e-9d11-2d2e2fba7c88"},
    )

    assert consent.status_code == 200
    assert consent.json()["contract_version"] == 1
    assert consent.json()["execution_enabled"] is True
    assert granted.status_code == 200
    assert queued.status_code == 202
    assert queued.json()["contract_version"] == 1
    assert queued.json()["task"]["id"] == 8
    assert captured["queued"] == (
        {"source_code": "print('safe')", "timeout_seconds": 10, "max_output_bytes": 32768},
        0,
        "sandbox-api:8a1f3e2a-1f3d-4b7e-9d11-2d2e2fba7c88",
    )


def test_sandbox_routes_fail_closed_without_consent_or_configuration():
    app = FastAPI()
    app.include_router(create_router(
        get_consent=lambda: {"enabled": False},
        grant_consent=lambda: {"enabled": True},
        revoke_consent=lambda: {"enabled": False},
        is_configured=lambda: True,
        queue_task=lambda *_args: {},
        get_source_limit=lambda: 12000,
        require_client=lambda: None,
    ))
    response = TestClient(app).post(
        "/api/sandbox/run", json={"source_code": "print('blocked')"}
    )
    assert response.status_code == 409


def test_sandbox_routes_require_explicit_consent_confirmation():
    captured = []
    app = FastAPI()
    app.include_router(create_router(
        get_consent=lambda: {"enabled": False},
        grant_consent=lambda: captured.append(True) or {"enabled": True},
        revoke_consent=lambda: {"enabled": False},
        is_configured=lambda: True,
        queue_task=lambda *_args: {},
        get_source_limit=lambda: 12000,
        require_client=lambda: None,
    ))
    response = TestClient(app).post("/api/sandbox/consent", json={"confirm": False})
    assert response.status_code == 422
    assert captured == []


def test_sandbox_routes_reject_nul_and_oversized_source():
    app = FastAPI()
    app.include_router(create_router(
        get_consent=lambda: {"enabled": True},
        grant_consent=lambda: {"enabled": True},
        revoke_consent=lambda: {"enabled": False},
        is_configured=lambda: True,
        queue_task=lambda *_args: {},
        get_source_limit=lambda: 12000,
        require_client=lambda: None,
    ))
    client = TestClient(app)
    assert client.post("/api/sandbox/run", json={"source_code": "bad\x00code"}).status_code == 422
    assert client.post("/api/sandbox/run", json={"source_code": "x" * 12001}).status_code == 422
