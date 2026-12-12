from fastapi import FastAPI
from fastapi.testclient import TestClient

from research.api import routes
from research.infrastructure import chat_client


def _app(monkeypatch, *, chat_enabled=False):
    monkeypatch.setattr(routes, "get_chat_limit", lambda: 12000)
    monkeypatch.setattr(routes, "validate_task_payload", lambda payload: (payload["message"].strip(), payload.get("history", [])))
    monkeypatch.setattr(routes, "validate_plan_payload", lambda payload: (payload["goal"].strip(), payload["max_steps"]))
    monkeypatch.setattr(routes, "queue_task", lambda task_type, payload: {
        "id": 31,
        "task_type": task_type,
        "status": "queued",
        "payload": payload,
    })
    monkeypatch.setattr(routes, "get_task", lambda task_id: {
        "id": task_id,
        "task_type": "research.plan",
        "status": "running",
        "checkpoint": {"phase": "step", "next_step_index": 1, "total_steps": 2, "plan": [{"title": "step"}]},
        "result": {},
        "error": None,
    })
    monkeypatch.setattr(routes, "require_loopback_client", lambda: None)
    if chat_enabled:
        monkeypatch.setattr(routes, "get_conversation", lambda conversation_id: {"id": conversation_id})
        monkeypatch.setattr(routes, "get_recent_history", lambda conversation_id, limit=30: [{"role": "user", "content": "trusted"}])
        monkeypatch.setattr(routes, "append_user_message", lambda conversation_id, message: {"id": 9, "content": message})
    app = FastAPI()
    app.include_router(routes.create_router())
    return TestClient(app)


def test_research_routes_queue_task_and_plan_through_module_owned_clients(monkeypatch):
    client = _app(monkeypatch)
    task = client.post(
        "/api/research/v1/tasks",
        json={"message": "  investigate  ", "history": [{"role": "user", "content": "hello"}]},
    )
    plan = client.post(
        "/api/research/v1/plans",
        json={"goal": " compare sources ", "max_steps": 3},
    )

    assert task.status_code == 202
    assert task.json()["contract_version"] == 1
    assert task.json()["task"]["id"] == 31
    assert plan.status_code == 202
    assert plan.json() == {
        "contract_version": 1,
        "task_id": 31,
        "task_type": "research.plan",
        "status": "queued",
        "max_steps": 3,
    }


def test_research_routes_use_server_conversation_history_and_append_user_turn(monkeypatch):
    client = _app(monkeypatch, chat_enabled=True)
    response = client.post(
        "/api/research/v1/tasks",
        json={
            "message": "follow-up",
            "history": [{"role": "assistant", "content": "untrusted browser history"}],
            "conversation_id": 9,
        },
    )
    assert response.status_code == 202
    assert response.json()["task"]["payload"]["history"] == [{"role": "user", "content": "trusted"}]


def test_research_routes_return_503_when_chat_is_unavailable(monkeypatch):
    monkeypatch.setattr(routes, "get_chat_limit", lambda: 12000)
    monkeypatch.setattr(routes, "get_conversation", lambda _id: (_ for _ in ()).throw(chat_client.ChatUnavailable()))
    monkeypatch.setattr(routes, "require_loopback_client", lambda: None)
    app = FastAPI()
    app.include_router(routes.create_router())

    response = TestClient(app).post(
        "/api/research/v1/tasks",
        json={"message": "follow-up", "conversation_id": 9},
    )
    assert response.status_code == 503


def test_research_routes_report_plan_progress_from_task_runtime_http_client(monkeypatch):
    client = _app(monkeypatch)
    response = client.get("/api/research/v1/plans/31")
    assert response.status_code == 200
    assert response.json()["contract_version"] == 1
    assert response.json()["completed_steps"] == 1
    assert response.json()["total_steps"] == 2


def test_research_routes_fail_closed_when_conversation_is_missing(monkeypatch):
    monkeypatch.setattr(routes, "get_chat_limit", lambda: 12000)
    monkeypatch.setattr(routes, "get_conversation", lambda _id: None)
    monkeypatch.setattr(routes, "require_loopback_client", lambda: None)
    app = FastAPI()
    app.include_router(routes.create_router())
    response = TestClient(app).post(
        "/api/research/v1/tasks",
        json={"message": "query", "conversation_id": 12},
    )
    assert response.status_code == 404


def test_versioned_task_execution_endpoint_dispatches_only_owned_research_task_types(monkeypatch):
    captured = {}

    def handle_answer(payload, **identity):
        captured["answer"] = (payload, identity)
        return {"answer": "ok"}

    monkeypatch.setattr(routes, "handle_research_task", handle_answer)
    monkeypatch.setattr(routes, "handle_research_plan_task", lambda payload, checkpoint, **identity: {
        "plan": payload["goal"], "checkpoint": checkpoint, "identity": identity
    })
    app = FastAPI()
    app.include_router(routes.create_router())
    client = TestClient(app, client=("127.0.0.1", 12345))

    answer = client.post(
        "/api/research/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "research.answer",
            "task_id": 41,
            "worker_id": "worker-1",
            "lease_epoch": 3,
            "payload": {"message": "query", "history": []},
        },
    )
    plan = client.post(
        "/api/research/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "research.plan",
            "task_id": 42,
            "worker_id": "worker-2",
            "lease_epoch": 4,
            "payload": {"goal": "compare", "max_steps": 2},
            "checkpoint": {"phase": "plan_created"},
        },
    )

    assert answer.status_code == 200
    assert answer.json() == {"contract_version": 1, "result": {"answer": "ok"}}
    assert captured["answer"] == (
        {"message": "query", "history": []},
        {"task_id": 41, "worker_id": "worker-1", "lease_epoch": 3},
    )
    assert plan.status_code == 200
    assert plan.json()["result"]["checkpoint"] == {"phase": "plan_created"}


def test_versioned_task_execution_endpoint_returns_retryable_interruption_contract(monkeypatch):
    monkeypatch.setattr(
        routes,
        "handle_research_task",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(routes.ResearchTaskInterrupted("paused")),
    )
    app = FastAPI()
    app.include_router(routes.create_router())
    response = TestClient(app, client=("127.0.0.1", 12345)).post(
        "/api/research/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "research.answer",
            "task_id": 41,
            "worker_id": "worker-1",
            "lease_epoch": 3,
            "payload": {"message": "query", "history": []},
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["error_code"] == "task_interrupted"
