"""FastAPI routes for Research, with Host integrations injected as ports."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt


class ResearchTaskRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=30)
    conversation_id: StrictInt | None = Field(default=None, ge=1)

    model_config = ConfigDict(extra="forbid")


class ResearchPlanRequest(BaseModel):
    goal: str = Field(min_length=1, max_length=12000)
    max_steps: StrictInt = Field(default=4, ge=2, le=5)

    model_config = ConfigDict(extra="forbid")


def create_router(
    *,
    queue_task: Callable[[str, dict[str, Any]], dict[str, Any]],
    get_task: Callable[[int], dict[str, Any] | None],
    validate_task_payload: Callable[[dict[str, Any]], tuple[str, list[dict[str, str]]]],
    validate_plan_payload: Callable[[dict[str, Any]], tuple[str, int]],
    get_chat_limit: Callable[[], int],
    get_conversation: Callable[[int], dict[str, Any] | None],
    get_recent_history: Callable[..., list[dict[str, str]]],
    append_user_message: Callable[[int, str], Any],
    require_client: Callable[..., Any],
    research_task_type: str = "research.answer",
    plan_task_type: str = "research.plan",
) -> APIRouter:
    """Create routes without importing Host, Chat or Task Runtime implementations."""
    if not callable(require_client):
        raise ValueError("require_client must be callable.")
    required = (
        queue_task, get_task, validate_task_payload, validate_plan_payload,
        get_chat_limit, get_conversation, get_recent_history, append_user_message,
    )
    if any(not callable(port) for port in required):
        raise ValueError("All Research route ports must be callable.")
    if not isinstance(research_task_type, str) or not research_task_type.strip():
        raise ValueError("research_task_type must be non-empty.")
    if not isinstance(plan_task_type, str) or not plan_task_type.strip():
        raise ValueError("plan_task_type must be non-empty.")

    router = APIRouter(
        prefix="/api/research",
        tags=["research-tasks"],
        dependencies=[Depends(require_client)],
    )

    @router.post("/tasks", status_code=202)
    def queue_research_task(request: ResearchTaskRequest) -> dict[str, Any]:
        try:
            chat_limit = get_chat_limit()
            if isinstance(chat_limit, bool) or not isinstance(chat_limit, int) or chat_limit < 1:
                raise ValueError("Configured Research input limit is invalid.")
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
                "message": request.message, "history": history,
            })
            payload: dict[str, Any] = {"message": message, "history": normalized_history}
            if request.conversation_id is not None:
                payload["conversation_id"] = request.conversation_id
                append_user_message(request.conversation_id, message)
            task = queue_task(research_task_type, payload)
        except HTTPException:
            raise
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Chat conversation not found.") from exc
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Research task could not be queued.") from exc
        return {"task": task, "conversation_id": request.conversation_id}

    @router.post("/plans", status_code=202)
    def queue_research_plan(request: ResearchPlanRequest) -> dict[str, Any]:
        try:
            chat_limit = get_chat_limit()
            if isinstance(chat_limit, bool) or not isinstance(chat_limit, int) or chat_limit < 1:
                raise ValueError("Configured Research input limit is invalid.")
            if len(request.goal) > chat_limit:
                raise HTTPException(
                    status_code=422,
                    detail=f"goal exceeds the configured chat input limit of {chat_limit} characters.",
                )
            goal, max_steps = validate_plan_payload({
                "goal": request.goal, "max_steps": request.max_steps,
            })
            task = queue_task(plan_task_type, {"goal": goal, "max_steps": max_steps})
        except HTTPException:
            raise
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Research plan could not be queued.") from exc
        return {
            "task_id": task["id"],
            "task_type": task["task_type"],
            "status": task["status"],
            "max_steps": max_steps,
        }

    @router.get("/plans/{task_id}")
    def get_research_plan_progress(task_id: int) -> dict[str, Any]:
        if isinstance(task_id, bool) or task_id < 1:
            raise HTTPException(status_code=422, detail="task_id must be a positive integer.")
        task = get_task(task_id)
        if task is None or task.get("task_type") != plan_task_type:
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
