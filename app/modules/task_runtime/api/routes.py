"""Portable task-management routes with queue, feature and authentication ports injected."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Collection

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StrictInt


class TaskCreateRequest(BaseModel):
    task_type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any]
    priority: StrictInt = Field(default=0, ge=-100000, le=100000)
    max_attempts: StrictInt = Field(default=1, ge=1, le=20)
    scheduled_at: datetime | None = None


class ManagedTaskCreateRequest(BaseModel):
    contract_version: StrictInt = 1
    task_type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any]
    dedupe_key: str = Field(min_length=1, max_length=200)
    priority: StrictInt = Field(default=0, ge=-100000, le=100000)
    max_attempts: StrictInt = Field(default=1, ge=1, le=20)
    expected_task_type: str | None = Field(default=None, min_length=1, max_length=100)
    expected_payload: dict[str, Any] | None = None
    parent_context: dict[str, Any] | None = None

    model_config = {"extra": "forbid"}


class TaskCheckpointRequest(BaseModel):
    contract_version: StrictInt = 1
    worker_id: str = Field(min_length=1, max_length=200)
    lease_epoch: StrictInt = Field(ge=1)
    checkpoint: dict[str, Any]

    model_config = {"extra": "forbid"}


class TaskPriorityRequest(BaseModel):
    priority: StrictInt = Field(ge=-100000, le=100000)


class TaskScheduleRequest(BaseModel):
    scheduled_at: datetime


def create_task_router(
    *,
    task_service: Any,
    require_client: Callable[..., Any],
    feature_managed_task_types: Collection[str],
    task_manager_error: type[BaseException],
    task_not_found_error: type[BaseException],
    cancel_linked_learning_job: Callable[[int], Any] | None = None,
) -> APIRouter:
    """Compose the generic task API without importing Host or feature modules."""
    required_methods = (
        "create_task", "list_tasks_page", "get_task", "delete_task",
        "list_task_events", "request_pause", "resume_task", "request_cancel",
        "update_task_priority", "reschedule_task",
    )
    if any(not callable(getattr(task_service, name, None)) for name in required_methods):
        raise ValueError("Task Runtime service port is incomplete.")
    if not callable(require_client):
        raise ValueError("Task Runtime authentication port must be callable.")
    if not isinstance(task_manager_error, type) or not issubclass(task_manager_error, BaseException):
        raise ValueError("task_manager_error must be an exception type.")
    if not isinstance(task_not_found_error, type) or not issubclass(task_not_found_error, task_manager_error):
        raise ValueError("task_not_found_error must extend task_manager_error.")
    if not isinstance(feature_managed_task_types, (set, frozenset, list, tuple)) or any(
        not isinstance(value, str) or not value.strip()
        for value in feature_managed_task_types
    ):
        raise ValueError("feature_managed_task_types must be a collection of non-empty strings.")
    if cancel_linked_learning_job is not None and not callable(cancel_linked_learning_job):
        raise ValueError("cancel_linked_learning_job must be callable when supplied.")

    managed_types = frozenset(feature_managed_task_types)
    router = APIRouter(
        prefix="/api/tasks",
        tags=["tasks"],
        dependencies=[Depends(require_client)],
    )

    def _raise_task_error(exc: BaseException) -> None:
        if isinstance(exc, task_not_found_error):
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    def _cancel_linked_job_if_needed(task: dict[str, Any], *, queued_only: bool) -> Any:
        if cancel_linked_learning_job is None or task.get("task_type") != "learning.run_job":
            return None
        if queued_only and task.get("status") not in {"queued", "paused"}:
            return None
        payload = task.get("payload")
        job_id = payload.get("job_id") if isinstance(payload, dict) else None
        if isinstance(job_id, bool) or not isinstance(job_id, int) or job_id < 1:
            return None
        return cancel_linked_learning_job(job_id)

    @router.post("", status_code=202)
    def create_task(request: TaskCreateRequest) -> dict[str, Any]:
        task_type = request.task_type.strip()
        if task_type in managed_types:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Feature-managed task types cannot be submitted through the generic task API; "
                    "use the owning feature workflow to enforce validation, consent, deduplication, and retry policy."
                ),
            )
        try:
            return task_service.create_task(
                request.task_type,
                request.payload,
                priority=request.priority,
                max_attempts=request.max_attempts,
                scheduled_at=request.scheduled_at,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("")
    def list_tasks(
        statuses: list[str] | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, max_length=256),
    ) -> dict[str, Any]:
        try:
            return task_service.list_tasks_page(statuses=statuses, limit=limit, cursor=cursor)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/v1/terminal-ids")
    def list_terminal_task_ids(
        limit: int = Query(default=1000, ge=1, le=1000),
        min_terminal_age_seconds: int = Query(default=60, ge=0, le=86400),
    ) -> dict[str, Any]:
        list_ids = getattr(task_service, "list_terminal_task_ids", None)
        if not callable(list_ids):
            raise HTTPException(status_code=503, detail="Terminal task ID listing is unavailable.")
        try:
            task_ids = list_ids(
                limit=limit,
                min_terminal_age_seconds=min_terminal_age_seconds,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"contract_version": 1, "task_ids": task_ids}

    @router.delete("/{task_id}")
    def delete_task(task_id: int) -> dict[str, Any]:
        task = task_service.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found.")
        try:
            _cancel_linked_job_if_needed(task, queued_only=True)
            return {"deleted": True, "task": task_service.delete_task(task_id)}
        except ValueError as exc:
            raise HTTPException(
                status_code=409, detail="The linked learning job could not be cancelled."
            ) from exc
        except task_manager_error as exc:
            _raise_task_error(exc)

    @router.get("/{task_id}/events")
    def get_task_events(
        task_id: int,
        limit: int = Query(default=50, ge=1, le=100),
        before_id: int | None = Query(default=None, ge=1),
    ) -> dict[str, Any]:
        if task_service.get_task(task_id) is None:
            raise HTTPException(status_code=404, detail="Task not found.")
        try:
            return task_service.list_task_events(task_id, limit=limit, before_id=before_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/{task_id}")
    def get_task(task_id: int) -> dict[str, Any]:
        task = task_service.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found.")
        return task

    @router.post("/{task_id}/pause")
    def pause_task(task_id: int) -> dict[str, Any]:
        try:
            return task_service.request_pause(task_id)
        except task_manager_error as exc:
            _raise_task_error(exc)

    @router.post("/{task_id}/resume")
    def resume_task(task_id: int) -> dict[str, Any]:
        try:
            return task_service.resume_task(task_id)
        except task_manager_error as exc:
            _raise_task_error(exc)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/{task_id}/cancel")
    def cancel_task(task_id: int) -> dict[str, Any]:
        task = task_service.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found.")
        try:
            linked_result = _cancel_linked_job_if_needed(task, queued_only=False)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if linked_result is not None:
            return linked_result
        try:
            return task_service.request_cancel(task_id)
        except task_manager_error as exc:
            _raise_task_error(exc)

    @router.patch("/{task_id}/priority")
    def set_task_priority(task_id: int, request: TaskPriorityRequest) -> dict[str, Any]:
        try:
            return task_service.update_task_priority(task_id, request.priority)
        except task_manager_error as exc:
            _raise_task_error(exc)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.patch("/{task_id}/schedule")
    def reschedule_task(task_id: int, request: TaskScheduleRequest) -> dict[str, Any]:
        try:
            return task_service.reschedule_task(task_id, request.scheduled_at)
        except task_manager_error as exc:
            _raise_task_error(exc)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Versioned module-to-module contract routes share the authenticated parent router.

    class _RemoteTaskContext:
        def __init__(self, value: dict[str, Any]) -> None:
            self.task_id = value["task_id"]
            self.worker_id = value["worker_id"]
            self.lease_epoch = value["lease_epoch"]

        def assert_current(
            self,
            _connection=None,
            *,
            expected_task_type: str | None = None,
            expected_payload: dict[str, Any] | None = None,
        ) -> None:
            owned = task_service.get_owned_task(
                self.task_id, self.worker_id, lease_epoch=self.lease_epoch
            )
            if expected_task_type is not None and (
                owned.get("task_type") != expected_task_type
                or owned.get("payload") != expected_payload
            ):
                raise task_manager_error("Parent task ownership contract does not match.")
            if owned.get("status") != "running":
                raise task_manager_error("Parent task is no longer actively running.")

    @router.post("/v1/managed", status_code=202)
    def create_managed_task(request: ManagedTaskCreateRequest) -> dict[str, Any]:
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported Task Runtime module contract version.")
        task_type = request.task_type.strip()
        if task_type not in managed_types:
            raise HTTPException(status_code=422, detail="Task type is not enabled for managed module dispatch.")
        if (request.expected_task_type is None) != (request.expected_payload is None):
            raise HTTPException(status_code=422, detail="Parent task expectations must be supplied together.")
        if (request.parent_context is None) != (request.expected_task_type is None):
            raise HTTPException(status_code=422, detail="Parent task context and expectations must be supplied together.")
        context = None
        if request.parent_context is not None:
            parent = request.parent_context
            if set(parent) != {"task_id", "worker_id", "lease_epoch"}:
                raise HTTPException(status_code=422, detail="Parent task context has an invalid shape.")
            if (
                isinstance(parent["task_id"], bool) or not isinstance(parent["task_id"], int) or parent["task_id"] < 1
                or not isinstance(parent["worker_id"], str) or not parent["worker_id"].strip()
                or isinstance(parent["lease_epoch"], bool) or not isinstance(parent["lease_epoch"], int) or parent["lease_epoch"] < 1
            ):
                raise HTTPException(status_code=422, detail="Parent task context values are invalid.")
            context = _RemoteTaskContext(parent)
        try:
            return task_service.create_task(
                task_type,
                request.payload,
                priority=request.priority,
                max_attempts=request.max_attempts,
                dedupe_key=request.dedupe_key,
                task_context=context,
                expected_task_type=request.expected_task_type,
                expected_payload=request.expected_payload,
            )
        except task_manager_error as exc:
            _raise_task_error(exc)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/v1/{task_id}")
    def get_managed_task(task_id: int) -> dict[str, Any]:
        task = task_service.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found.")
        return {"contract_version": 1, "task": task}

    @router.get("/v1/by-dedupe-key/{dedupe_key}")
    def get_task_by_dedupe_key(dedupe_key: str) -> dict[str, Any]:
        task = task_service.get_task_by_dedupe_key(dedupe_key)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found.")
        return task

    @router.post("/v1/{task_id}/checkpoint")
    def save_managed_task_checkpoint(
        task_id: int,
        request: TaskCheckpointRequest,
    ) -> dict[str, Any]:
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported Task Runtime checkpoint contract version.")
        save_checkpoint = getattr(task_service, "save_checkpoint", None)
        if not callable(save_checkpoint):
            raise HTTPException(status_code=503, detail="Task checkpoint storage is unavailable.")
        try:
            task = save_checkpoint(
                task_id,
                request.worker_id,
                request.checkpoint,
                lease_epoch=request.lease_epoch,
            )
        except task_manager_error as exc:
            _raise_task_error(exc)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"contract_version": 1, "task": task}

    @router.post("/v1/{task_id}/cancel")
    def cancel_managed_task(task_id: int) -> dict[str, Any]:
        try:
            return task_service.request_cancel(task_id)
        except task_manager_error as exc:
            _raise_task_error(exc)

    return router


__all__ = [
    "TaskCreateRequest", "ManagedTaskCreateRequest", "TaskPriorityRequest", "TaskScheduleRequest",
    "create_task_router",
]
