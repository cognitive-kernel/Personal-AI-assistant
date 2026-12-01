from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.programming.api.routes import create_router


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
