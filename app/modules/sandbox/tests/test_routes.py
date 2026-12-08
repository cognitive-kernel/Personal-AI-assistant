from fastapi import FastAPI
from fastapi.testclient import TestClient

from sandbox_runner.api import routes


def _app(monkeypatch, captured):
    def queue_task(payload, priority, dedupe_key):
        captured["queued"] = (payload, priority, dedupe_key)
        return {"id": 8, "status": "queued", "task_type": "sandbox.run_python", "payload": payload}

    monkeypatch.setattr(routes, "get_consent", lambda: {"enabled": True})
    monkeypatch.setattr(routes, "grant_consent", lambda: {"enabled": True})
    monkeypatch.setattr(routes, "revoke_consent", lambda: {"enabled": False})
    monkeypatch.setattr(routes, "is_configured", lambda: True)
    monkeypatch.setattr(routes, "queue_task", queue_task)
    monkeypatch.setattr(routes, "get_source_limit", lambda: 12000)
    monkeypatch.setattr(routes, "require_loopback_client", lambda: None)

    app = FastAPI()
    app.include_router(routes.create_router())
    return app


def test_sandbox_routes_use_module_owned_consent_and_task_runtime_client(monkeypatch):
    captured = {}
    client = TestClient(_app(monkeypatch, captured))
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


def test_sandbox_routes_fail_closed_without_consent_or_configuration(monkeypatch):
    monkeypatch.setattr(routes, "get_consent", lambda: {"enabled": False})
    monkeypatch.setattr(routes, "is_configured", lambda: True)
    monkeypatch.setattr(routes, "queue_task", lambda *_args: {})
    monkeypatch.setattr(routes, "get_source_limit", lambda: 12000)
    monkeypatch.setattr(routes, "require_loopback_client", lambda: None)
    app = FastAPI()
    app.include_router(routes.create_router())

    response = TestClient(app).post(
        "/api/sandbox/run", json={"source_code": "print('blocked')"}
    )
    assert response.status_code == 409


def test_sandbox_routes_require_explicit_consent_confirmation(monkeypatch):
    captured = []
    monkeypatch.setattr(routes, "get_consent", lambda: {"enabled": False})
    monkeypatch.setattr(routes, "grant_consent", lambda: captured.append(True) or {"enabled": True})
    monkeypatch.setattr(routes, "is_configured", lambda: True)
    monkeypatch.setattr(routes, "queue_task", lambda *_args: {})
    monkeypatch.setattr(routes, "get_source_limit", lambda: 12000)
    monkeypatch.setattr(routes, "require_loopback_client", lambda: None)
    app = FastAPI()
    app.include_router(routes.create_router())

    response = TestClient(app).post("/api/sandbox/consent", json={"confirm": False})
    assert response.status_code == 422
    assert captured == []


def test_sandbox_routes_reject_nul_and_oversized_source(monkeypatch):
    monkeypatch.setattr(routes, "get_consent", lambda: {"enabled": True})
    monkeypatch.setattr(routes, "is_configured", lambda: True)
    monkeypatch.setattr(routes, "queue_task", lambda *_args: {})
    monkeypatch.setattr(routes, "get_source_limit", lambda: 12000)
    monkeypatch.setattr(routes, "require_loopback_client", lambda: None)
    app = FastAPI()
    app.include_router(routes.create_router())
    client = TestClient(app)

    assert client.post("/api/sandbox/run", json={"source_code": "bad\x00code"}).status_code == 422
    assert client.post("/api/sandbox/run", json={"source_code": "x" * 12001}).status_code == 422


def test_sandbox_routes_degrade_when_task_runtime_is_unavailable(monkeypatch):
    monkeypatch.setattr(routes, "get_consent", lambda: {"enabled": True})
    monkeypatch.setattr(routes, "is_configured", lambda: True)
    monkeypatch.setattr(routes, "queue_task", lambda *_args: (_ for _ in ()).throw(RuntimeError("unavailable")))
    monkeypatch.setattr(routes, "get_source_limit", lambda: 12000)
    monkeypatch.setattr(routes, "require_loopback_client", lambda: None)
    app = FastAPI()
    app.include_router(routes.create_router())

    response = TestClient(app).post(
        "/api/sandbox/run", json={"source_code": "print('safe')"}
    )
    assert response.status_code == 503



def test_sandbox_routes_forward_bounded_stdin_in_versioned_task_payload(monkeypatch):
    captured = {}
    client = TestClient(_app(monkeypatch, captured))
    response = client.post(
        "/api/sandbox/run",
        json={
            "source_code": "print(input())",
            "input_data": '{"values":[2,3]}\n',
            "request_id": "8a1f3e2a-1f3d-4b7e-9d11-2d2e2fba7c88",
        },
    )
    assert response.status_code == 202
    assert captured["queued"][0]["input_data"] == '{"values":[2,3]}\n'


def test_sandbox_routes_reject_oversized_stdin(monkeypatch):
    captured = {}
    client = TestClient(_app(monkeypatch, captured))
    response = client.post(
        "/api/sandbox/run",
        json={"source_code": "print(input())", "input_data": "x" * 8193},
    )
    assert response.status_code == 422
    assert "input_data" not in captured.get("queued", ({},))[0]
