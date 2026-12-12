"""Standalone versioned Programming task API."""
from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..adapters.llm_runtime import ProgrammingLLMRuntimeError
from ..application.tasks import (
    ProgrammingTaskInterrupted,
    handle_programming_task,
)
from ..domain.contracts import PROGRAMMING_TASK_TYPE, validate_payload
from ..infrastructure import task_runtime_client
from .security import require_loopback_client


class ProgrammingTaskRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=6000)
    context: str = Field(default="", max_length=65536)

    model_config = ConfigDict(extra="forbid")


class ProgrammingExecutionRequest(BaseModel):
    contract_version: StrictInt = 1
    task_type: str = Field(min_length=1, max_length=100)
    task_id: StrictInt = Field(ge=1)
    worker_id: str = Field(min_length=1, max_length=200)
    lease_epoch: StrictInt = Field(ge=1)
    payload: dict[str, Any]
    checkpoint: dict[str, Any] | None = None

    model_config = ConfigDict(extra="forbid")


def create_router(
    *,
    queue_task: Callable[[str, dict[str, str]], dict[str, Any]] | None = None,
    validate: Callable[[dict[str, Any]], tuple[str, str]] | None = None,
    require_client: Callable[..., Any] | None = None,
) -> APIRouter:
    """Create the public router; defaults use Programming-owned clients and auth."""
    if queue_task is None:
        def queue_task(task_type: str, payload: dict[str, str]) -> dict[str, Any]:
            return task_runtime_client.create_managed_task(
                task_type,
                payload,
                dedupe_key=f"programming:{uuid.uuid4().hex}",
                priority=0,
                max_attempts=2,
            )
    elif not callable(queue_task):
        raise ValueError("queue_task must be callable.")
    validator = validate or validate_payload
    if not callable(validator):
        raise ValueError("validate must be callable.")
    auth = require_client or require_loopback_client
    if not callable(auth):
        raise ValueError("require_client must be callable.")

    router = APIRouter(
        prefix="/api/programming",
        tags=["programming-assistance"],
        dependencies=[Depends(auth)],
    )

    @router.post("/tasks", status_code=202)
    def queue_programming_task(request: ProgrammingTaskRequest) -> dict[str, Any]:
        try:
            instruction, context = validator({
                "instruction": request.instruction,
                "context": request.context,
            })
            task = queue_task(
                PROGRAMMING_TASK_TYPE,
                {"instruction": instruction, "context": context},
            )
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail="Programming task could not be queued.",
            ) from exc
        return {
            "contract_version": 1,
            "task": task,
            "message": "Programming assistance queued. Generated code is not executed automatically.",
        }

    @router.post("/v1/tasks/execute")
    def execute_programming_task(request: ProgrammingExecutionRequest) -> dict[str, Any]:
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported Programming task contract version.")
        if request.task_type != PROGRAMMING_TASK_TYPE:
            raise HTTPException(status_code=422, detail="Task type is not handled by Programming.")
        try:
            result = handle_programming_task(
                request.payload,
                request.checkpoint,
                task_id=request.task_id,
                worker_id=request.worker_id,
                lease_epoch=request.lease_epoch,
            )
        except ProgrammingTaskInterrupted as exc:
            raise HTTPException(
                status_code=409,
                detail={"error_code": "task_interrupted", "message": str(exc)},
            ) from exc
        except task_runtime_client.TaskRuntimeUnavailable as exc:
            raise HTTPException(status_code=503, detail="Task Runtime is unavailable.") from exc
        except ProgrammingLLMRuntimeError as exc:
            status = 503 if exc.retryable else 422
            raise HTTPException(status_code=status, detail="Programming model request failed.") from exc
        except (ValueError, TypeError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"contract_version": 1, "result": result}

    return router


__all__ = [
    "ProgrammingTaskRequest",
    "ProgrammingExecutionRequest",
    "create_router",
]
