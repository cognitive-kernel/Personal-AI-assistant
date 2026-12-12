import pytest


fastapi = pytest.importorskip("fastapi")
HTTPException = fastapi.HTTPException

from app.modules.task_runtime.api.routes import create_task_router, TaskCreateRequest, ManagedTaskCreateRequest, TaskCheckpointRequest, TaskLookupRequest, TaskCheckpointByIdRequest


class TaskError(RuntimeError):
    pass


class NotFound(TaskError):
    pass


class FakeTaskService:
    def __init__(self):
        self.created = []
        self.by_key = None
    def create_task(self, task_type, payload, **kwargs):
        if kwargs.get("task_context") is not None:
            kwargs["task_context"].assert_current(
                expected_task_type=kwargs.get("expected_task_type"),
                expected_payload=kwargs.get("expected_payload"),
            )
        self.created.append((task_type, payload, kwargs))
        return {"id": 1, "task_type": task_type, "payload": payload, "dedupe_key": kwargs.get("dedupe_key")}
    def get_task_by_dedupe_key(self, key): return self.by_key
    def get_owned_task(self, task_id, worker_id, *, lease_epoch):
        return {"id": task_id, "worker_id": worker_id, "lease_epoch": lease_epoch, "task_type": "parent.job", "payload": {"parent": 1}, "status": "running"}
    def list_tasks_page(self, **kwargs): return {"items": [], "next_cursor": None}
    def list_terminal_task_ids(self, **kwargs): return [7, 9]
    def get_task(self, task_id): return {"id": task_id, "task_type": "generic", "status": "queued", "payload": {}}
    def save_checkpoint(self, task_id, worker_id, checkpoint, *, lease_epoch): return {"id": task_id, "worker_id": worker_id, "lease_epoch": lease_epoch, "checkpoint": checkpoint}
    def delete_task(self, task_id): return {"id": task_id}
    def list_task_events(self, task_id, **kwargs): return {"events": []}
    def request_pause(self, task_id): return {"id": task_id, "status": "pause_requested"}
    def resume_task(self, task_id): return {"id": task_id, "status": "queued"}
    def request_cancel(self, task_id): return {"id": task_id, "status": "cancel_requested"}
    def update_task_priority(self, task_id, priority): return {"id": task_id, "priority": priority}
    def reschedule_task(self, task_id, scheduled_at): return {"id": task_id, "scheduled_at": scheduled_at}


def test_task_routes_are_composed_from_injected_ports():
    router = create_task_router(
        task_service=FakeTaskService(),
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    paths = {getattr(route, "path_format", route.path) for route in router.routes}
    assert paths == {
        "/api/tasks",
        "/api/tasks/{task_id}",
        "/api/tasks/{task_id}/events",
        "/api/tasks/{task_id}/pause",
        "/api/tasks/{task_id}/resume",
        "/api/tasks/{task_id}/cancel",
        "/api/tasks/{task_id}/priority",
        "/api/tasks/{task_id}/schedule",
        "/api/tasks/v1/managed",
        "/api/tasks/v1/{task_id}",
        "/api/tasks/v1/get",
        "/api/tasks/v1/{task_id}/checkpoint",
        "/api/tasks/v1/checkpoint",
        "/api/tasks/v1/by-dedupe-key/{dedupe_key}",
        "/api/tasks/v1/{task_id}/cancel",
        "/api/tasks/v1/terminal-ids",
    }
    assert router.dependencies


def test_generic_task_route_blocks_feature_managed_types():
    router = create_task_router(
        task_service=FakeTaskService(),
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(route for route in router.routes if route.path == "/api/tasks" and "POST" in route.methods)
    with pytest.raises(HTTPException) as error:
        route.endpoint(TaskCreateRequest(task_type="learning.run_job", payload={}))
    assert getattr(error.value, "status_code", None) == 422


def test_versioned_managed_task_contract_supports_dedupe_and_parent_fencing():
    service = FakeTaskService()
    router = create_task_router(
        task_service=service,
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(route for route in router.routes if route.path == "/api/tasks/v1/managed")
    result = route.endpoint(ManagedTaskCreateRequest(
        contract_version=1,
        task_type="learning.run_job",
        payload={"job_id": 42},
        dedupe_key="learning-job:42",
        expected_task_type="parent.job",
        expected_payload={"parent": 1},
        parent_context={"task_id": 8, "worker_id": "worker-1", "lease_epoch": 3},
    ))
    assert result["dedupe_key"] == "learning-job:42"
    assert service.created[0][2]["expected_task_type"] == "parent.job"


def test_versioned_managed_task_contract_rejects_unmanaged_type():
    router = create_task_router(
        task_service=FakeTaskService(),
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(route for route in router.routes if route.path == "/api/tasks/v1/managed")
    with pytest.raises(HTTPException) as error:
        route.endpoint(ManagedTaskCreateRequest(
            task_type="other.run",
            payload={},
            dedupe_key="other:1",
        ))
    assert error.value.status_code == 422


def test_versioned_task_lookup_uses_dedupe_key():
    service = FakeTaskService()
    service.by_key = {"id": 7, "task_type": "learning.run_job", "status": "queued"}
    router = create_task_router(
        task_service=service,
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(route for route in router.routes if route.path == "/api/tasks/v1/by-dedupe-key/{dedupe_key}")
    assert route.endpoint("learning-job:42")["id"] == 7


def test_terminal_task_id_contract_returns_only_settled_ids():
    router = create_task_router(
        task_service=FakeTaskService(),
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(route for route in router.routes if route.path == "/api/tasks/v1/terminal-ids")
    result = route.endpoint(limit=20, min_terminal_age_seconds=45)
    assert result == {"contract_version": 1, "task_ids": [7, 9]}


def test_terminal_task_id_contract_fails_closed_when_store_does_not_support_it():
    service = FakeTaskService()
    service.list_terminal_task_ids = None
    router = create_task_router(
        task_service=service,
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(route for route in router.routes if route.path == "/api/tasks/v1/terminal-ids")
    with pytest.raises(HTTPException) as error:
        route.endpoint(limit=20, min_terminal_age_seconds=45)
    assert error.value.status_code == 503


def test_versioned_task_lookup_returns_contract_envelope():
    router = create_task_router(
        task_service=FakeTaskService(),
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(route for route in router.routes if route.path == "/api/tasks/v1/{task_id}")
    result = route.endpoint(task_id=12)
    assert result == {
        "contract_version": 1,
        "task": {
            "id": 12,
            "task_type": "generic",
            "status": "queued",
            "payload": {},
        },
    }


def test_versioned_checkpoint_contract_validates_lease_and_returns_task():
    router = create_task_router(
        task_service=FakeTaskService(),
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(route for route in router.routes if route.path == "/api/tasks/v1/{task_id}/checkpoint")
    request = TaskCheckpointRequest(
        contract_version=1,
        worker_id="worker-1",
        lease_epoch=4,
        checkpoint={"phase": "research"},
    )
    result = route.endpoint(task_id=12, request=request)
    assert result == {
        "contract_version": 1,
        "task": {
            "id": 12,
            "worker_id": "worker-1",
            "lease_epoch": 4,
            "checkpoint": {"phase": "research"},
        },
    }


def test_standalone_api_app_uses_only_module_owned_services(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.modules.task_runtime.api import create_app

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "standalone.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "standalone.lock"))
    app = create_app()
    with TestClient(app, client=("127.0.0.1", 12345)) as client:
        response = client.get("/api/tasks/v1/terminal-ids")

    assert response.status_code == 200
    assert response.json() == {"contract_version": 1, "task_ids": []}
    assert (tmp_path / "standalone.sqlite3").is_file()


def test_public_router_factory_does_not_require_host_service_injection():
    from app.modules.task_runtime.api import create_router

    router = create_router()
    paths = {route.path for route in router.routes}
    assert "/api/tasks/v1/managed" in paths
    assert "/api/tasks/v1/{task_id}/checkpoint" in paths


def test_versioned_task_contract_exposes_worker_id_not_private_lease_owner():
    class OwnedTaskService(FakeTaskService):
        def get_task(self, task_id):
            return {
                "id": task_id,
                "task_type": "research.answer",
                "status": "running",
                "lease_owner": "worker-1",
                "lease_epoch": 8,
            }

    router = create_task_router(
        task_service=OwnedTaskService(),
        require_client=lambda: None,
        feature_managed_task_types={"research.answer"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    route = next(
        item for item in router.routes
        if item.path == "/api/tasks/v1/{task_id}" and "GET" in item.methods
    )
    response = route.endpoint(task_id=52)

    assert response["contract_version"] == 1
    assert response["task"]["worker_id"] == "worker-1"
    assert response["task"]["lease_epoch"] == 8
    assert "lease_owner" not in response["task"]


def test_standalone_cli_starts_the_module_owned_asgi_application(monkeypatch):
    import sys
    from types import SimpleNamespace

    from app.modules.task_runtime import __main__ as cli
    from app.modules.task_runtime import api

    calls = {}
    monkeypatch.setitem(
        sys.modules,
        "uvicorn",
        SimpleNamespace(run=lambda app, **kwargs: calls.update(app=app, **kwargs)),
    )
    monkeypatch.setattr(api, "create_app", lambda: "standalone-asgi-app", raising=False)
    monkeypatch.setenv("TASK_RUNTIME_API_HOST", "127.0.0.1")
    monkeypatch.setenv("TASK_RUNTIME_API_PORT", "8123")
    monkeypatch.setenv("TASK_RUNTIME_LOG_LEVEL", "warning")

    cli.main()

    assert calls == {
        "app": "standalone-asgi-app",
        "host": "127.0.0.1",
        "port": 8123,
        "log_level": "warning",
    }


def test_standalone_cli_rejects_invalid_port(monkeypatch):
    import sys
    from types import SimpleNamespace

    from app.modules.task_runtime import __main__ as cli

    monkeypatch.setitem(sys.modules, "uvicorn", SimpleNamespace(run=lambda *_args, **_kwargs: None))
    monkeypatch.setenv("TASK_RUNTIME_API_PORT", "not-a-port")
    with pytest.raises(SystemExit, match="must be an integer"):
        cli.main()


def test_versioned_task_lookup_is_not_shadowed_by_generic_task_route():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    router = create_task_router(
        task_service=FakeTaskService(),
        require_client=lambda: None,
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    app = FastAPI()
    app.include_router(router)

    with TestClient(app, client=("127.0.0.1", 12345)) as client:
        response = client.get("/api/tasks/v1/12")

    assert response.status_code == 200
    assert response.json()["contract_version"] == 1
    assert response.json()["task"]["id"] == 12


def test_fixed_path_task_lookup_and_checkpoint_contracts():
    service = FakeTaskService()
    router = create_task_router(
        task_service=service,
        worker_status_provider=lambda: {},
        feature_managed_task_types={"learning.run_job"},
        task_manager_error=TaskError,
        task_not_found_error=NotFound,
    )
    lookup = next(route for route in router.routes if route.path == "/api/tasks/v1/get")
    lookup_result = lookup.endpoint(TaskLookupRequest(task_id=12))
    assert lookup_result["contract_version"] == 1
    assert lookup_result["task"]["id"] == 12

    checkpoint = next(route for route in router.routes if route.path == "/api/tasks/v1/checkpoint")
    saved = checkpoint.endpoint(
        TaskCheckpointByIdRequest(
            task_id=12,
            worker_id="worker-1",
            lease_epoch=3,
            checkpoint={"phase": "fixed-path"},
        )
    )
    assert saved["contract_version"] == 1
    assert saved["task"]["checkpoint"] == {"phase": "fixed-path"}

