import pytest


fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from engineering_module.api.routes import build_autonomous_engineering_router


class BrokerSetupError(RuntimeError):
    status_code = 503
    code = "BROKER_SETUP_FAILED"
    retryable = True
    safe_details = {}


class TaskRuntimeUnavailable(RuntimeError):
    pass


class FakeTaskRuntime:
    TaskRuntimeUnavailable = TaskRuntimeUnavailable

    def __init__(self, tasks=None, *, unavailable=False):
        self.tasks = tasks or {}
        self.unavailable = unavailable
        self.created = []

    def get_task(self, task_id):
        if self.unavailable:
            raise self.TaskRuntimeUnavailable()
        return self.tasks.get(task_id)

    def create_managed_task(self, task_type, payload, *, dedupe_key):
        if self.unavailable:
            raise self.TaskRuntimeUnavailable()
        task = {
            "id": 41,
            "task_type": task_type,
            "status": "queued",
            "payload": payload,
            "dedupe_key": dedupe_key,
        }
        self.created.append(task)
        return task


def make_client(runtime, loopback_calls):
    def resolve_dependency(name):
        if name == "_task_runtime_client":
            return runtime
        raise AssertionError(f"Unexpected dependency resolution: {name}")

    router, exports = build_autonomous_engineering_router(
        resolve_dependency=resolve_dependency,
        route_class=APIRoute,
        loopback_dependency=lambda: loopback_calls.append(True),
        setup_broker=lambda: {"status": "ready"},
        broker_setup_error=BrokerSetupError,
    )
    app = FastAPI()
    app.include_router(router)
    return TestClient(app), exports


def test_autonomous_engineering_routes_are_host_composed():
    router, exports = build_autonomous_engineering_router(
        resolve_dependency=lambda name: None,
        route_class=APIRoute,
        loopback_dependency=lambda: None,
        setup_broker=lambda: {"status": "ready"},
        broker_setup_error=BrokerSetupError,
    )
    paths = {route.path for route in router.routes}
    assert "/api/autonomous-engineering/status" in paths
    assert "/api/autonomous-engineering/broker/setup" in paths
    assert "/api/autonomous-engineering/dispatch" in paths
    assert "/api/autonomous-engineering/runs/{run_id}/logs" in paths
    assert "/api/autonomous-engineering/runs" in paths
    assert "/api/autonomous-engineering/runs/cleanup/{task_id}" in paths
    assert "/api/autonomous-engineering/v1/tasks/execute" in paths
    assert any("DELETE" in route.methods for route in router.routes if route.path == "/api/autonomous-engineering/runs")
    assert "delete_all_autonomous_engineering_runs" in exports
    assert "get_autonomous_engineering_cleanup_status" in exports
    assert "execute_autonomous_engineering_task" in exports
    assert "autonomous_engineering_status" in exports
    assert "autonomous_engineering_setup_broker" in exports


def test_cleanup_delete_requires_explicit_confirmation_and_enqueues_task():
    runtime = FakeTaskRuntime()
    loopback_calls = []
    client, _ = make_client(runtime, loopback_calls)

    rejected = client.delete("/api/autonomous-engineering/runs")
    assert rejected.status_code == 422
    assert runtime.created == []

    accepted = client.delete("/api/autonomous-engineering/runs?confirm=true")
    assert accepted.status_code == 202
    assert accepted.json()["task_id"] == 41
    assert accepted.json()["task_type"] == "autonomous_engineering.cleanup_runs"
    assert len(runtime.created) == 1
    assert loopback_calls == [True, True]


@pytest.mark.parametrize(
    ("task", "expected_status"),
    [
        ({"id": 7, "task_type": "autonomous_engineering.cleanup_runs", "status": "running"}, 200),
        ({"id": 7, "task_type": "unrelated.task", "status": "running"}, 404),
    ],
)
def test_cleanup_status_only_exposes_cleanup_task_types(task, expected_status):
    client, _ = make_client(FakeTaskRuntime(tasks={7: task}), [])
    response = client.get("/api/autonomous-engineering/runs/cleanup/7")
    assert response.status_code == expected_status


def test_cleanup_status_returns_404_for_missing_task_and_503_when_runtime_unavailable():
    missing_client, _ = make_client(FakeTaskRuntime(), [])
    unavailable_client, _ = make_client(FakeTaskRuntime(unavailable=True), [])

    assert missing_client.get("/api/autonomous-engineering/runs/cleanup/99").status_code == 404
    assert unavailable_client.get("/api/autonomous-engineering/runs/cleanup/7").status_code == 503


def test_task_execute_rejects_invalid_contract_and_unowned_task():
    runtime = FakeTaskRuntime(
        tasks={
            7: {
                "id": 7,
                "task_type": "autonomous_engineering.cleanup_runs",
                "status": "queued",
                "payload": {"confirm": True},
            }
        }
    )
    client, _ = make_client(runtime, [])

    malformed = client.post("/api/autonomous-engineering/v1/tasks/execute", json={})
    assert malformed.status_code == 422

    unsupported = client.post(
        "/api/autonomous-engineering/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "unsupported.task",
            "task_id": 7,
            "worker_id": "worker-1",
            "lease_epoch": 1,
            "payload": {},
            "checkpoint": None,
        },
    )
    assert unsupported.status_code == 422

    unowned = client.post(
        "/api/autonomous-engineering/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "autonomous_engineering.cleanup_runs",
            "task_id": 7,
            "worker_id": "worker-1",
            "lease_epoch": 1,
            "payload": {"confirm": True},
            "checkpoint": None,
        },
    )
    assert unowned.status_code == 409
