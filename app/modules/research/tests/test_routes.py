from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.research.api.routes import create_router


def _ports(captured):
    def queue_task(task_type, payload):
        captured.setdefault("queued", []).append((task_type, payload))
        return {"id": 31, "task_type": task_type, "status": "queued"}

    return {
        "queue_task": queue_task,
        "get_task": lambda task_id: captured.get("tasks", {}).get(task_id),
        "validate_task_payload": lambda payload: (
            payload["message"].strip(), payload.get("history", [])
        ),
        "validate_plan_payload": lambda payload: (
            payload["goal"].strip(), payload["max_steps"]
        ),
        "get_chat_limit": lambda: 12000,
        "get_conversation": lambda conversation_id: {"id": conversation_id},
        "get_recent_history": lambda conversation_id, *, limit: [{"role": "user", "content": "trusted"}],
        "append_user_message": lambda conversation_id, message: captured.setdefault(
            "appended", []
        ).append((conversation_id, message)),
        "require_client": lambda: None,
    }


def test_research_routes_queue_task_and_plan_through_injected_ports():
    captured = {}
    app = FastAPI()
    app.include_router(create_router(**_ports(captured)))
    client = TestClient(app)

    task = client.post("/api/research/tasks", json={"message": "  investigate  "})
    plan = client.post("/api/research/plans", json={"goal": " compare sources ", "max_steps": 3})

    assert task.status_code == 202
    assert task.json()["task"]["id"] == 31
    assert plan.status_code == 202
    assert plan.json() == {
        "task_id": 31, "task_type": "research.plan", "status": "queued", "max_steps": 3
    }
    assert captured["queued"][0][0] == "research.answer"
    assert captured["queued"][0][1]["message"] == "investigate"
    assert captured["queued"][1] == ("research.plan", {"goal": "compare sources", "max_steps": 3})


def test_research_routes_use_server_conversation_history_and_append_user_turn():
    captured = {}
    app = FastAPI()
    app.include_router(create_router(**_ports(captured)))
    response = TestClient(app).post(
        "/api/research/tasks",
        json={
            "message": "follow-up",
            "history": [{"role": "assistant", "content": "untrusted browser history"}],
            "conversation_id": 9,
        },
    )
    assert response.status_code == 202
    payload = captured["queued"][0][1]
    assert payload["history"] == [{"role": "user", "content": "trusted"}]
    assert captured["appended"] == [(9, "follow-up")]


def test_research_routes_report_plan_progress_from_injected_task_reader():
    captured = {
        "tasks": {
            31: {
                "task_type": "research.plan",
                "status": "running",
                "checkpoint": {"phase": "step", "next_step_index": 1, "total_steps": 2},
                "result": {},
                "error": None,
            }
        }
    }
    app = FastAPI()
    app.include_router(create_router(**_ports(captured)))
    response = TestClient(app).get("/api/research/plans/31")
    assert response.status_code == 200
    assert response.json()["completed_steps"] == 1
    assert response.json()["total_steps"] == 2


def test_research_routes_fail_closed_when_conversation_is_missing():
    ports = _ports({})
    ports["get_conversation"] = lambda _conversation_id: None
    app = FastAPI()
    app.include_router(create_router(**ports))
    response = TestClient(app).post(
        "/api/research/tasks", json={"message": "query", "conversation_id": 12}
    )
    assert response.status_code == 404
