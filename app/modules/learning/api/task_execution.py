"""Versioned HTTP entrypoint for Learning-owned Task Runtime handlers."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from ..application import practical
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
    if request.task_type != practical.LEARNING_PRACTICAL_TASK_TYPE:
        raise HTTPException(status_code=422, detail="Task type is not handled by Learning.")
    try:
        result = practical.handle_practical_task(
            request.payload,
            request.checkpoint,
            task_id=request.task_id,
            worker_id=request.worker_id,
            lease_epoch=request.lease_epoch,
        )
    except practical.PracticalTaskInterrupted as exc:
        raise HTTPException(
            status_code=409,
            detail={"error_code": "task_interrupted", "contract_version": 1},
        ) from exc
    except practical.PracticalTaskRuntimeUnavailable as exc:
        raise HTTPException(status_code=503, detail="Learning Task Runtime lease or checkpoint API is unavailable.") from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Learning practical execution dependency is unavailable.") from exc
    return {"contract_version": 1, "result": result}


__all__ = ["LearningTaskExecutionRequest", "router", "execute_learning_task"]
