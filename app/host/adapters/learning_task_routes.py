"""Host-owned HTTP facade for Learning's read-only task status UI.

Learning's browser assets call only Learning endpoints. The Host injects the
Task Runtime read port here; the Learning package never imports Task Runtime.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from ... import task_manager
from .task_routes import require_loopback_client

router = APIRouter(
    prefix="/api/learning/tasks",
    tags=["learning-task-status"],
    dependencies=[Depends(require_loopback_client)],
)


@router.get("")
def list_learning_tasks(
    limit: int = Query(default=100, ge=1, le=100),
    cursor: str | None = Query(default=None, max_length=256),
) -> dict:
    """Expose bounded task summaries through the Learning-owned UI namespace."""
    try:
        return task_manager.list_tasks_page(limit=limit, cursor=cursor)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{task_id}/events")
def list_learning_task_events(
    task_id: int,
    limit: int = Query(default=100, ge=1, le=100),
    before_id: int | None = Query(default=None, ge=1),
) -> dict:
    """Expose lifecycle events for a task already referenced by a Learning job."""
    if task_manager.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    try:
        return task_manager.list_task_events(task_id, limit=limit, before_id=before_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


__all__ = ["router", "list_learning_tasks", "list_learning_task_events"]
