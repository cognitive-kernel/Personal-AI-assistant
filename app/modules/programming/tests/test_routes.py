from fastapi import FastAPI
from fastapi.testclient import TestClient

from programming.api.routes import create_router


def test_programming_route_uses_injected_validation_queue_and_auth_ports():
    captured = {}
    auth_calls = []

    def queue_task(task_type, payload):
        captured["task_type"] = task_type
        captured["payload"] = payload
        return {"id": 41, "status": "queued"}

    def validate(payload):
        captured["validated_input"] = payload
        return payload["instruction"].strip(), payload["context"][:32]

    def require_client():
        auth_calls.append(True)

    app = FastAPI()
    app.include_router(create_router(
        queue_task=queue_task,
        validate=validate,
        require_client=require_client,
    ))
    response = TestClient(app).post(
        "/api/programming/tasks",
        json={"instruction": "  explain this  ", "context": "source"},
    )

    assert response.status_code == 202
    assert response.json()["task"]["id"] == 41
    assert captured["task_type"] == "programming.assist"
    assert captured["payload"] == {"instruction": "explain this", "context": "source"}
    assert auth_calls == [True]


def test_programming_route_rejects_invalid_input_without_queueing():
    queued = []
    app = FastAPI()
    app.include_router(create_router(queue_task=lambda *args: queued.append(args) or {}, require_client=lambda: None))
    response = TestClient(app).post(
        "/api/programming/tasks",
        json={"instruction": "", "context": ""},
    )
    assert response.status_code == 422
    assert queued == []


def test_programming_route_maps_queue_failure_to_generic_service_error():
    app = FastAPI()
    app.include_router(create_router(
        queue_task=lambda *_args: (_ for _ in ()).throw(RuntimeError("private path")),
        require_client=lambda: None,
    ))
    response = TestClient(app).post(
        "/api/programming/tasks",
        json={"instruction": "write a test"},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Programming task could not be queued."
    assert "private path" not in response.text


def test_default_programming_router_queues_through_module_owned_task_runtime(monkeypatch):
    from programming.api import routes

    captured = {}
    monkeypatch.setattr(
        routes.task_runtime_client,
        "create_managed_task",
        lambda task_type, payload, **kwargs: captured.update(
            task_type=task_type, payload=payload, kwargs=kwargs
        ) or {"id": 52, "task_type": task_type, "status": "queued"},
    )
    app = FastAPI()
    app.include_router(create_router())
    response = TestClient(app, client=("127.0.0.1", 12345)).post(
        "/api/programming/tasks",
        json={"instruction": "explain this", "context": "source"},
    )
    assert response.status_code == 202
    assert response.json()["contract_version"] == 1
    assert captured["task_type"] == "programming.assist"
    assert captured["kwargs"]["max_attempts"] == 2


def test_programming_execution_endpoint_returns_versioned_result(monkeypatch):
    from programming.api import routes

    captured = {}

    def handler(payload, checkpoint, **identity):
        captured["request"] = (payload, checkpoint, identity)
        return {"reply": "suggested code", "execution_performed": False}

    monkeypatch.setattr(routes, "handle_programming_task", handler)
    app = FastAPI()
    app.include_router(create_router())
    response = TestClient(app, client=("127.0.0.1", 12345)).post(
        "/api/programming/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "programming.assist",
            "task_id": 41,
            "worker_id": "worker-1",
            "lease_epoch": 3,
            "payload": {"instruction": "explain", "context": ""},
            "checkpoint": {"phase": "queued"},
        },
    )
    assert response.status_code == 200
    assert response.json() == {
        "contract_version": 1,
        "result": {"reply": "suggested code", "execution_performed": False},
    }
    assert captured["request"][2] == {
        "task_id": 41,
        "worker_id": "worker-1",
        "lease_epoch": 3,
    }


def test_programming_execution_endpoint_returns_task_interrupted_contract(monkeypatch):
    from programming.api import routes

    monkeypatch.setattr(
        routes,
        "handle_programming_task",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(routes.ProgrammingTaskInterrupted("paused")),
    )
    app = FastAPI()
    app.include_router(create_router())
    response = TestClient(app, client=("127.0.0.1", 12345)).post(
        "/api/programming/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "programming.assist",
            "task_id": 41,
            "worker_id": "worker-1",
            "lease_epoch": 3,
            "payload": {"instruction": "explain", "context": ""},
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["error_code"] == "task_interrupted"
