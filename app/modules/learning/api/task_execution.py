"""Versioned HTTP entrypoint for Learning-owned Task Runtime handlers."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from ..application import practical, learning_service, task_lifecycle
from ..infrastructure import task_runtime_client
from .security import require_loopback_client


class LearningTaskExecutionRequest(BaseModel):
    contract_version: StrictInt = Field(ge=1, le=1)
    task_type: StrictStr = Field(min_length=1, max_length=100)
    task_id: StrictInt = Field(ge=1)
    worker_id: StrictStr = Field(min_length=1, max_length=200)
    lease_epoch: StrictInt = Field(ge=1)
    payload: dict[str, Any]
    checkpoint: dict[str, Any] | None = None

    model_config = ConfigDict(extra="forbid")


# Backward-compatible public request name used by existing module routers.
ModuleTaskExecutionRequest = LearningTaskExecutionRequest


class _HTTPTaskContext:
    """Lease assertion backed only by Task Runtime's public HTTP contract."""

    def __init__(self, request: LearningTaskExecutionRequest) -> None:
        self.task_id = request.task_id
        self.worker_id = request.worker_id
        self.lease_epoch = request.lease_epoch

    def assert_current(
        self,
        _connection=None,
        *,
        expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ) -> None:
        task = task_runtime_client.get_task(self.task_id)
        owner = task.get("worker_id", task.get("lease_owner")) if isinstance(task, dict) else None
        if (
            not isinstance(task, dict)
            or task.get("id") != self.task_id
            or task.get("status") != "running"
            or owner != self.worker_id
            or task.get("lease_epoch") != self.lease_epoch
            or (expected_task_type is not None and task.get("task_type") != expected_task_type)
            or (expected_payload is not None and task.get("payload") != expected_payload)
        ):
            raise task_runtime_client.TaskRuntimeUnavailable(
                "Task Runtime no longer confirms ownership of this Learning task."
            )


router = APIRouter(
    prefix="/api/learning/v1",
    tags=["learning-task-execution"],
    dependencies=[Depends(require_loopback_client)],
)


@router.post("/tasks/execute")
def execute_learning_task(request: LearningTaskExecutionRequest) -> dict[str, Any]:
    """Execute Learning task types using primitive lease identity over HTTP."""
    if request.contract_version != 1:
        raise HTTPException(status_code=422, detail="Unsupported Learning task contract version.")
    try:
        if request.task_type == practical.LEARNING_PRACTICAL_TASK_TYPE:
            result = practical.handle_practical_task(
                request.payload,
                request.checkpoint,
                task_id=request.task_id,
                worker_id=request.worker_id,
                lease_epoch=request.lease_epoch,
            )
        elif request.task_type == task_lifecycle.LEARNING_TASK_TYPE:
            job_id = request.payload.get("job_id")
            if isinstance(job_id, bool) or not isinstance(job_id, int) or job_id < 1:
                raise ValueError("Learning job task payload must contain a positive job_id.")
            context = _HTTPTaskContext(request)
            learning_service.run_job(
                job_id,
                task_context=context,
                expected_task_type=request.task_type,
                expected_payload=request.payload,
            )
            result = {"job_id": job_id, "status": "processed"}
        else:
            raise HTTPException(status_code=422, detail="Task type is not handled by Learning.")
    except practical.PracticalTaskInterrupted as exc:
        raise HTTPException(
            status_code=409,
            detail={"error_code": "task_interrupted", "contract_version": 1},
        ) from exc
    except (practical.PracticalTaskRuntimeUnavailable, task_runtime_client.TaskRuntimeUnavailable) as exc:
        raise HTTPException(status_code=503, detail="Learning Task Runtime lease or checkpoint API is unavailable.") from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Learning execution dependency is unavailable.") from exc
    return {"contract_version": 1, "result": result}


def execute_module_task(request: ModuleTaskExecutionRequest) -> dict[str, Any]:
    """Compatibility alias for the original versioned module task entrypoint."""
    return execute_learning_task(request)


__all__ = [
    "LearningTaskExecutionRequest",
    "ModuleTaskExecutionRequest",
    "router",
    "execute_learning_task",
    "execute_module_task",
]
