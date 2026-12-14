"""Host-owned HTTP facade for Learning's read-only task status UI.

Learning's browser assets call only Learning endpoints. The Host injects the
Task Runtime read port here; the Learning package never imports Task Runtime.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, Field

from ... import learning, learning_tasks as _learning_tasks, task_manager
from .task_routes import require_loopback_client

enqueue_learning_task = _learning_tasks.enqueue_learning_task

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
    task_id: Annotated[int, Path(ge=1)],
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


class LearningJobCreateRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=300)
    source_text: str | None = None


job_router = APIRouter(
    prefix="/api/learning/jobs",
    tags=["learning-jobs"],
    dependencies=[Depends(require_loopback_client)],
)


@job_router.post("", status_code=202)
def create_learning_job(request: LearningJobCreateRequest) -> dict:
    """Create a durable Learning job and enqueue it through Task Runtime."""
    try:
        job = learning.create_job(request.topic, source_text=request.source_text)
        task = enqueue_learning_task(int(job["id"]))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {**job, "task_id": task["id"]}


__all__ = [
    "router",
    "job_router",
    "create_learning_job",
    "list_learning_tasks",
    "list_learning_task_events",
]
