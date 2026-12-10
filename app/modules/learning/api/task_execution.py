"""Versioned HTTP entrypoint for Learning-owned Task Runtime handlers."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from ..application import candidate_lifecycle, curriculum_tasks, knowledge_graph, practical, review_tasks, task_lifecycle
from ..infrastructure import database as learning_database
from ..infrastructure import ollama_client, task_runtime_adapter
from ..infrastructure.task_runtime_adapter import LearningTaskInterrupted, RemoteTaskContext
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
        else:
            context = RemoteTaskContext(
                task_id=request.task_id,
                worker_id=request.worker_id,
                lease_epoch=request.lease_epoch,
                task_type=request.task_type,
                payload=request.payload,
                checkpoint=request.checkpoint,
            )
            if request.task_type == task_lifecycle.LEARNING_TASK_TYPE:
                result = task_lifecycle.handle_learning_job(
                    request.payload,
                    request.checkpoint,
                    context,
                    task_runtime=task_runtime_adapter.task_runtime,
                    learning_connection=learning_database.connect,
                    ollama_error_type=ollama_client.OllamaError,
                )
            elif request.task_type == curriculum_tasks.CURRICULUM_TASK_TYPE:
                result = curriculum_tasks.handle_curriculum_task(
                    request.payload, request.checkpoint, context
                )
            elif request.task_type == "learning.review_graph_edge":
                edge_id = request.payload.get("edge_id")
                if not edge_id:
                    raise ValueError("Learning graph review requires edge_id.")
                result = knowledge_graph.review_edge(
                    edge_id,
                    task_context=context,
                    expected_task_type=request.task_type,
                    expected_payload=request.payload,
                )
            elif request.task_type == review_tasks.LEARNING_REVIEW_TASK_TYPE:
                result = review_tasks.handle_candidate_review(
                    request.payload, request.checkpoint, context
                )
            elif request.task_type == review_tasks.LEARNING_SANDBOX_REVIEW_TASK_TYPE:
                result = review_tasks.handle_candidate_sandbox_review(
                    request.payload, request.checkpoint, context
                )
            elif request.task_type == "learning.validate_candidate":
                candidate_id = request.payload.get("candidate_id")
                if not candidate_id:
                    raise ValueError("Candidate validation requires candidate_id.")
                readiness = candidate_lifecycle.candidate_readiness(candidate_id)
                if not readiness or readiness.get("status") != "ready":
                    raise ValueError("Candidate is not ready for validation.")
                expected_sha = request.payload.get("candidate_sha256")
                if expected_sha and readiness.get("candidate_sha256") != expected_sha:
                    raise ValueError("Candidate changed after validation was queued.")
                context.checkpoint({
                    "phase": "validation_started",
                    "candidate_id": candidate_id,
                    "candidate_sha256": readiness.get("candidate_sha256"),
                })
                result = candidate_lifecycle.validate_candidate_with_models(
                    candidate_id, task_context=context
                )
            else:
                raise HTTPException(status_code=422, detail="Task type is not handled by Learning.")
    except (LearningTaskInterrupted, practical.PracticalTaskInterrupted) as exc:
        raise HTTPException(
            status_code=409,
            detail={"error_code": "task_interrupted", "contract_version": 1},
        ) from exc
    except (
        practical.PracticalTaskRuntimeUnavailable,
        task_runtime_client.TaskRuntimeUnavailable,
    ) as exc:
        raise HTTPException(status_code=503, detail="Learning Task Runtime lease or checkpoint API is unavailable.") from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Learning task execution dependency is unavailable.") from exc
    return {"contract_version": 1, "result": result}


__all__ = ["LearningTaskExecutionRequest", "router", "execute_learning_task"]
