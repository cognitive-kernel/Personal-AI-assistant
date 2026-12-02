"""FastAPI routes for Programming, with all Host services injected."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..domain.contracts import PROGRAMMING_TASK_TYPE, validate_payload


class ProgrammingTaskRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=6000)
    context: str = Field(default="", max_length=65536)

    model_config = ConfigDict(extra="forbid")


def create_router(
    *,
    queue_task: Callable[[str, dict[str, str]], dict[str, Any]],
    validate: Callable[[dict[str, Any]], tuple[str, str]] | None = None,
    require_client: Callable[..., Any],
) -> APIRouter:
    """Create routes without importing Host task queues, settings or auth code."""
    if not callable(require_client):
        raise ValueError("require_client must be callable.")
    if not callable(queue_task):
        raise ValueError("queue_task must be callable.")
    validator = validate or (lambda payload: validate_payload(payload))
    if not callable(validator):
        raise ValueError("validate must be callable.")
    router = APIRouter(
        prefix="/api/programming",
        tags=["programming-assistance"],
        dependencies=[Depends(require_client)],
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
            "task": task,
            "message": "Programming assistance queued. Generated code is not executed automatically.",
        }

    return router
