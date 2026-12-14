"""Research HTTP routes using module-owned Chat and Task Runtime clients."""
from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath

import os
import uuid
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..domain import planner, task_contracts
from ..application.tasks import (
    ResearchTaskInterrupted,
    handle_research_task,
)
from ..application.plan_tasks import handle_research_plan_task
from ..infrastructure import chat_client, ollama_client, task_runtime_client
from .security import require_loopback_client


class ResearchTaskRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=30)
    conversation_id: StrictInt | None = Field(default=None, ge=1)

    model_config = ConfigDict(extra="forbid")


class ResearchPlanRequest(BaseModel):
    goal: str = Field(min_length=1, max_length=12000)
    max_steps: StrictInt = Field(default=4, ge=2, le=5)

    model_config = ConfigDict(extra="forbid")


class ResearchExecutionRequest(BaseModel):
    contract_version: StrictInt = 1
    task_type: str = Field(min_length=1, max_length=100)
    task_id: StrictInt = Field(ge=1)
    worker_id: str = Field(min_length=1, max_length=200)
    lease_epoch: StrictInt = Field(ge=1)
    payload: dict[str, Any]
    checkpoint: dict[str, Any] | None = None

    model_config = ConfigDict(extra="forbid")


RESEARCH_TASK_TYPE = "research.answer"
RESEARCH_PLAN_TASK_TYPE = "research.plan"


def get_chat_limit() -> int:
    raw = os.environ.get("RESEARCH_MAX_CHAT_INPUT_CHARS", "12000").strip()
    try:
        limit = int(raw)
    except ValueError as exc:
        raise ValueError("RESEARCH_MAX_CHAT_INPUT_CHARS must be an integer.") from exc
    if not 1 <= limit <= 12000:
        raise ValueError("RESEARCH_MAX_CHAT_INPUT_CHARS must be between 1 and 12000.")
    return limit


def validate_task_payload(payload: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    return task_contracts.validate_payload(payload)


def validate_plan_payload(payload: dict[str, Any]) -> tuple[str, int]:
    return planner.validate_plan_payload(payload)


def queue_task(task_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    return task_runtime_client.create_managed_task(
        task_type,
        payload,
        dedupe_key=f"research:{task_type}:{uuid.uuid4()}",
        priority=0,
        max_attempts=2,
    )


def get_task(task_id: int) -> dict[str, Any] | None:
    return task_runtime_client.get_task(task_id)


def get_conversation(conversation_id: int) -> dict[str, Any] | None:
    return chat_client.get_conversation(conversation_id)


def get_recent_history(conversation_id: int, *, limit: int = 30) -> list[dict[str, str]]:
    return chat_client.get_recent_history(conversation_id, limit=limit)


def append_user_message(conversation_id: int, content: str) -> dict[str, Any]:
    return chat_client.append_user_message(conversation_id, content)


def create_router() -> APIRouter:
    router = APIRouter(
        prefix="/api/research",
        tags=["research-tasks"],
        dependencies=[Depends(require_loopback_client)],
    )

    @router.post("/v1/tasks/execute")
    def execute_research_task(request: ResearchExecutionRequest) -> dict[str, Any]:
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported Research task execution contract version.")
        try:
            if request.task_type == RESEARCH_TASK_TYPE:
                result = handle_research_task(
                    request.payload,
                    task_id=request.task_id,
                    worker_id=request.worker_id,
                    lease_epoch=request.lease_epoch,
                )
            elif request.task_type == RESEARCH_PLAN_TASK_TYPE:
                result = handle_research_plan_task(
                    request.payload,
                    request.checkpoint,
                    task_id=request.task_id,
                    worker_id=request.worker_id,
                    lease_epoch=request.lease_epoch,
                )
            else:
                raise HTTPException(status_code=422, detail="Task type is not handled by Research.")
        except ResearchTaskInterrupted as exc:
            raise HTTPException(
                status_code=409,
                detail={"error_code": "task_interrupted", "message": str(exc)},
            ) from exc
        except (task_contracts.ResearchTaskValidationError, ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (task_runtime_client.TaskRuntimeUnavailable, chat_client.ChatUnavailable) as exc:
            raise HTTPException(status_code=503, detail="Research dependency is unavailable.") from exc
        except ollama_client.OllamaUnavailable as exc:
            status = 503 if getattr(exc, "retryable", False) else 422
            raise HTTPException(status_code=status, detail="Research model request failed.") from exc
        return {"contract_version": 1, "result": result}

    @router.post("/v1/tasks", status_code=202)
    @router.post("/tasks", status_code=202, include_in_schema=False)
    def queue_research_task(request: ResearchTaskRequest) -> dict[str, Any]:
        try:
            chat_limit = get_chat_limit()
            if len(request.message) > chat_limit:
                raise HTTPException(
                    status_code=422,
                    detail=f"message exceeds the configured chat input limit of {chat_limit} characters.",
                )
            history = request.history
            if request.conversation_id is not None:
                if get_conversation(request.conversation_id) is None:
                    raise HTTPException(status_code=404, detail="Chat conversation not found.")
                history = get_recent_history(request.conversation_id, limit=30)
            message, normalized_history = validate_task_payload({
                "message": request.message,
                "history": history,
            })
            payload: dict[str, Any] = {
                "message": message,
                "history": normalized_history,
            }
            if request.conversation_id is not None:
                payload["conversation_id"] = request.conversation_id
                append_user_message(request.conversation_id, message)
            task = queue_task(RESEARCH_TASK_TYPE, payload)
        except HTTPException:
            raise
        except chat_client.ChatConversationNotFound as exc:
            raise HTTPException(status_code=404, detail="Chat conversation not found.") from exc
        except (chat_client.ChatUnavailable, task_runtime_client.TaskRuntimeUnavailable) as exc:
            raise HTTPException(status_code=503, detail="Research dependency is unavailable.") from exc
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Research task could not be queued.") from exc
        return {
            "contract_version": 1,
            "task": task,
            "conversation_id": request.conversation_id,
        }

    @router.post("/v1/plans", status_code=202)
    @router.post("/plans", status_code=202, include_in_schema=False)
    def queue_research_plan(request: ResearchPlanRequest) -> dict[str, Any]:
        try:
            chat_limit = get_chat_limit()
            if len(request.goal) > chat_limit:
                raise HTTPException(
                    status_code=422,
                    detail=f"goal exceeds the configured chat input limit of {chat_limit} characters.",
                )
            goal, max_steps = validate_plan_payload({
                "goal": request.goal,
                "max_steps": request.max_steps,
            })
            task = queue_task(
                RESEARCH_PLAN_TASK_TYPE,
                {"goal": goal, "max_steps": max_steps},
            )
        except HTTPException:
            raise
        except task_runtime_client.TaskRuntimeUnavailable as exc:
            raise HTTPException(status_code=503, detail="Task Runtime is unavailable.") from exc
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Research plan could not be queued.") from exc
        return {
            "contract_version": 1,
            "task_id": task["id"],
            "task_type": task["task_type"],
            "status": task["status"],
            "max_steps": max_steps,
        }

    @router.get("/v1/plans/{task_id}")
    @router.get("/plans/{task_id}", include_in_schema=False)
    def get_research_plan_progress(task_id: Annotated[int, ApiPath(ge=1)]otated[int, ApiPath(ge=1)]) -> dict[str, Any]:
        if isinstance(task_id, bool) or task_id < 1:
            raise HTTPException(status_code=422, detail="task_id must be a positive integer.")
        try:
            task = get_task(task_id)
        except task_runtime_client.TaskRuntimeUnavailable as exc:
            raise HTTPException(status_code=503, detail="Task Runtime is unavailable.") from exc
        if task is None or task.get("task_type") != RESEARCH_PLAN_TASK_TYPE:
            raise HTTPException(status_code=404, detail="Research plan task not found.")
        checkpoint = task.get("checkpoint") if isinstance(task.get("checkpoint"), dict) else {}
        result = task.get("result") if isinstance(task.get("result"), dict) else {}
        progress_source = result or checkpoint
        plan = progress_source.get("plan", [])
        completed_results = progress_source.get(
            "results", progress_source.get("completed_results", [])
        )
        if not isinstance(plan, list):
            plan = []
        if not isinstance(completed_results, list):
            completed_results = []
        return {
            "contract_version": 1,
            "task_id": task_id,
            "status": task.get("status"),
            "phase": checkpoint.get("phase"),
            "completed_steps": result.get(
                "completed_steps", checkpoint.get("next_step_index", len(completed_results))
            ),
            "total_steps": result.get("total_steps", checkpoint.get("total_steps", len(plan))),
            "plan": plan,
            "results": completed_results,
            "error": task.get("error"),
        }

    return router
