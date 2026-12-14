"""FastAPI routes for Sandbox using module-owned consent, configuration and HTTP clients."""
from __future__ import annotations

import os
import uuid
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from ..application import consent as sandbox_consent
from ..application.tasks import (
    SANDBOX_LANGUAGE_TASK_TYPE,
    SANDBOX_TASK_TYPE,
    SandboxConsentRevoked,
    SandboxTaskInterrupted,
    handle_sandbox_task,
    handler_from_environment,
)
from ..infrastructure import task_runtime_client
from .security import require_loopback_client


class ConsentGrantRequest(BaseModel):
    confirm: StrictBool
    model_config = ConfigDict(extra="forbid")


class SandboxRunRequest(BaseModel):
    source_code: str = Field(min_length=1, max_length=65536)
    input_data: str = Field(default="", max_length=8192)
    timeout_seconds: StrictInt = Field(default=10, ge=1, le=120)
    max_output_bytes: StrictInt = Field(default=32768, ge=1, le=65536)
    priority: StrictInt = Field(default=0, ge=-100000, le=100000)
    request_id: UUID | None = None
    model_config = ConfigDict(extra="forbid")


class SandboxExecutionRequest(BaseModel):
    contract_version: StrictInt = 1
    task_type: str = Field(min_length=1, max_length=100)
    task_id: StrictInt = Field(ge=1)
    worker_id: str = Field(min_length=1, max_length=200)
    lease_epoch: StrictInt = Field(ge=1)
    payload: dict[str, Any]
    checkpoint: dict[str, Any] | None = None

    model_config = ConfigDict(extra="forbid")


def get_consent() -> dict[str, Any]:
    return sandbox_consent.get_consent()


def grant_consent() -> dict[str, Any]:
    return sandbox_consent.grant_consent()


def revoke_consent() -> dict[str, Any]:
    return sandbox_consent.revoke_consent()


def is_configured() -> bool:
    try:
        return handler_from_environment() is not None
    except ValueError:
        return False


def get_source_limit() -> int:
    raw = os.environ.get("SANDBOX_SOURCE_MAX_CHARS", "12000").strip()
    try:
        limit = int(raw)
    except ValueError as exc:
        raise ValueError("SANDBOX_SOURCE_MAX_CHARS must be an integer.") from exc
    if not 1 <= limit <= 65536:
        raise ValueError("SANDBOX_SOURCE_MAX_CHARS must be between 1 and 65536.")
    return limit


def queue_task(
    payload: dict[str, Any],
    priority: int,
    dedupe_key: str,
) -> dict[str, Any]:
    task = task_runtime_client.create_managed_task(SANDBOX_TASK_TYPE, payload, dedupe_key=dedupe_key, priority=priority)
    if task is None:
        raise RuntimeError("Task Runtime is disabled or unavailable.")
    return task


def create_router() -> APIRouter:
    router = APIRouter(
        prefix="/api/sandbox",
        tags=["sandbox"],
        dependencies=[Depends(require_loopback_client)],
    )

    @router.get("/consent")
    def read_consent() -> dict[str, Any]:
        try:
            consent = get_consent()
            configured = bool(is_configured())
        except Exception as exc:
            raise HTTPException(
                status_code=503, detail="Sandbox consent or runtime configuration is unavailable."
            ) from exc
        return {
            "contract_version": 1,
            "consent": consent,
            "runtime_configured": configured,
            "execution_enabled": bool(consent.get("enabled") and configured),
        }

    @router.post("/consent")
    def create_consent(request: ConsentGrantRequest) -> dict[str, Any]:
        if request.confirm is not True:
            raise HTTPException(status_code=422, detail="Explicit confirmation is required.")
        try:
            if not is_configured():
                raise HTTPException(
                    status_code=409,
                    detail="Sandbox is not configured. Verify its executable and pinned image first.",
                )
            return {"consent": grant_consent()}
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Sandbox consent could not be stored.") from exc

    @router.delete("/consent")
    def delete_consent() -> dict[str, Any]:
        try:
            return {"consent": revoke_consent()}
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Sandbox consent could not be revoked.") from exc

    @router.post("/run", status_code=202)
    def queue_execution(request: SandboxRunRequest) -> dict[str, Any]:
        try:
            limit = get_source_limit()
            if len(request.source_code) > limit:
                raise HTTPException(
                    status_code=422,
                    detail=f"source_code exceeds the configured programming source limit of {limit} characters.",
                )
            if "\x00" in request.source_code:
                raise HTTPException(status_code=422, detail="source_code must not contain NUL characters.")
            if len(request.source_code.encode("utf-8")) > 64 * 1024:
                raise HTTPException(status_code=422, detail="source_code exceeds the 64 KiB limit.")
            consent = get_consent()
            if not consent.get("enabled"):
                raise HTTPException(
                    status_code=409, detail="Sandbox execution requires explicit user consent."
                )
            if not is_configured():
                raise HTTPException(status_code=409, detail="Sandbox execution is not configured.")
            payload = {
                "source_code": request.source_code,
                "timeout_seconds": request.timeout_seconds,
                "max_output_bytes": request.max_output_bytes,
            }
            if request.input_data:
                payload["input_data"] = request.input_data
            request_id = request.request_id or uuid.uuid4()
            dedupe_key = f"sandbox-api:{request_id}"
            task = queue_task(payload, request.priority, dedupe_key)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Sandbox task could not be queued.") from exc
        return {
            "contract_version": 1,
            "task": task,
            "message": "Sandbox execution queued. Results are available through the local task API.",
        }

    @router.post("/v1/tasks/execute")
    def execute_sandbox_task(request: SandboxExecutionRequest) -> dict[str, Any]:
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported Sandbox task contract version.")
        if request.task_type not in {SANDBOX_TASK_TYPE, SANDBOX_LANGUAGE_TASK_TYPE}:
            raise HTTPException(status_code=422, detail="Task type is not handled by Sandbox.")
        try:
            result = handle_sandbox_task(
                request.payload,
                request.checkpoint,
                task_id=request.task_id,
                worker_id=request.worker_id,
                lease_epoch=request.lease_epoch,
                allow_language_runners=request.task_type == SANDBOX_LANGUAGE_TASK_TYPE,
            )
        except SandboxTaskInterrupted as exc:
            raise HTTPException(
                status_code=409,
                detail={"error_code": "task_interrupted", "message": str(exc)},
            ) from exc
        except SandboxConsentRevoked as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except task_runtime_client.TaskRuntimeUnavailable as exc:
            raise HTTPException(status_code=503, detail="Task Runtime is unavailable.") from exc
        except (ValueError, TypeError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail="Sandbox execution runtime failed.") from exc
        return {"contract_version": 1, "result": result}

    return router
