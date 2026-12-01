import pytest


fastapi = pytest.importorskip("fastapi")
HTTPException = fastapi.HTTPException

from app.modules.task_runtime.api.routes import create_task_router, TaskCreateRequest


class TaskError(RuntimeError):
    pass


class NotFound(TaskError):
    pass


class FakeTaskService:
    def create_task(self, task_type, payload, **kwargs):
        return {"id": 1, "task_type": task_type, "payload": payload}
    def list_tasks_page(self, **kwargs): return {"items": [], "next_cursor": None}
    def get_task(self, task_id): return {"id": task_id, "task_type": "generic", "status": "queued", "payload": {}}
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
    paths = {route.path for route in router.routes}
    assert paths == {
        "/api/tasks",
        "/api/tasks/{task_id}",
        "/api/tasks/{task_id}/events",
        "/api/tasks/{task_id}/pause",
        "/api/tasks/{task_id}/resume",
        "/api/tasks/{task_id}/cancel",
        "/api/tasks/{task_id}/priority",
        "/api/tasks/{task_id}/schedule",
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
