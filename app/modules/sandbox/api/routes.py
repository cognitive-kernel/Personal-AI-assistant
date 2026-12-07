"""FastAPI routes for Sandbox with consent, queue and policy ports injected."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt


class ConsentGrantRequest(BaseModel):
    confirm: StrictBool
    model_config = ConfigDict(extra="forbid")


class SandboxRunRequest(BaseModel):
    source_code: str = Field(min_length=1, max_length=65536)
    timeout_seconds: StrictInt = Field(default=10, ge=1, le=120)
    max_output_bytes: StrictInt = Field(default=32768, ge=1, le=65536)
    priority: StrictInt = Field(default=0, ge=-100000, le=100000)
    request_id: UUID | None = None
    model_config = ConfigDict(extra="forbid")


def create_router(
    *,
    get_consent: Callable[[], dict[str, Any]],
    grant_consent: Callable[[], dict[str, Any]],
    revoke_consent: Callable[[], dict[str, Any]],
    is_configured: Callable[[], bool],
    queue_task: Callable[[dict[str, Any], int, str | None], dict[str, Any]],
    get_source_limit: Callable[[], int],
    require_client: Callable[..., Any],
    task_type: str = "sandbox.run_python",
) -> APIRouter:
    if not callable(require_client):
        raise ValueError("require_client must be callable.")
    ports = (get_consent, grant_consent, revoke_consent, is_configured,
             queue_task, get_source_limit)
    if any(not callable(port) for port in ports):
        raise ValueError("All Sandbox route ports must be callable.")
    if not isinstance(task_type, str) or not task_type.strip():
        raise ValueError("task_type must be non-empty.")

    router = APIRouter(
        prefix="/api/sandbox",
        tags=["sandbox"],
        dependencies=[Depends(require_client)],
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
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
                raise ValueError("Configured Sandbox source limit is invalid.")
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
            dedupe_key = f"sandbox-api:{request.request_id}" if request.request_id is not None else None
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

    return router
