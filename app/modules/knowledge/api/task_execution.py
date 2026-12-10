"""Versioned Knowledge task execution endpoint."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Callable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import verification
from ..infrastructure import task_runtime_client

router = APIRouter(prefix="/api/knowledge/v1/tasks", tags=["Knowledge Tasks"])
_handler: Callable[..., dict[str, Any]] | None = None
sandbox_consent_enabled: Callable[[], bool] = lambda: False
fetch_public_document: Callable[..., Any] = lambda *_args, **_kwargs: None
review_claim_against_source: Callable[..., Any] = lambda **_kwargs: None


def _verify_live_source_excerpt(source_url: str, stored_excerpt: str) -> str:
    return verification._verify_live_source_excerpt(
        source_url, stored_excerpt, fetch_public_document
    )


def _task_mutation_guard(context: RemoteTaskContext, payload: dict[str, Any]):
    if callable(getattr(context, "mutation_guard", None)):
        return context.mutation_guard(
            expected_task_type=verification.FACTUAL_VERIFY_TASK_TYPE,
            expected_payload=payload,
        )

    @contextmanager
    def fallback_guard():
        context.assert_current(
            expected_task_type=verification.FACTUAL_VERIFY_TASK_TYPE,
            expected_payload=payload,
        )
        try:
            yield None
        finally:
            context.assert_current(
                expected_task_type=verification.FACTUAL_VERIFY_TASK_TYPE,
                expected_payload=payload,
            )

    return fallback_guard()


def _dynamic_sandbox_consent_enabled():
    return sandbox_consent_enabled()


def _dynamic_fetch_public_document(*args, **kwargs):
    return fetch_public_document(*args, **kwargs)


def _dynamic_review_claim_against_source(**kwargs):
    return review_claim_against_source(**kwargs)


def _dynamic_verify_live_source_excerpt(source_url, stored_excerpt):
    return _verify_live_source_excerpt(source_url, stored_excerpt)


def _build_handler(sandbox_handler):
    return verification.build_handler(
        sandbox_handler,
        task_mutation_guard=_task_mutation_guard,
        sandbox_consent_enabled=_dynamic_sandbox_consent_enabled,
        fetch_public_document=_dynamic_fetch_public_document,
        review_claim_against_source=_dynamic_review_claim_against_source,
        verify_live_source_excerpt=_dynamic_verify_live_source_excerpt,
    )


FACTUAL_VERIFY_TASK_TYPE = verification.FACTUAL_VERIFY_TASK_TYPE
get_verification_candidate = verification.get_verification_candidate
bounded_summary_json = verification.bounded_summary_json
runtime_version = verification.runtime_version
validate_domain_test_harness = verification.validate_domain_test_harness
validate_test_harness = verification.validate_test_harness
wrapped_harness = verification.wrapped_harness


class KnowledgeTaskInterrupted(RuntimeError):
    """The remote Task Runtime lease no longer belongs to this Knowledge worker."""


class KnowledgeTaskExecutionRequest(BaseModel):
    contract_version: int = Field(default=1, ge=1, le=1)
    task_type: str = Field(min_length=1, max_length=160)
    task_id: int = Field(ge=1)
    worker_id: str = Field(min_length=1, max_length=200)
    lease_epoch: int = Field(ge=1)
    payload: dict[str, Any]
    checkpoint: dict[str, Any] | None = None


class RemoteTaskContext:
    """Task context backed exclusively by the versioned Task Runtime HTTP contract."""

    def __init__(self, request: KnowledgeTaskExecutionRequest) -> None:
        self.task_id = request.task_id
        self.worker_id = request.worker_id
        self.lease_epoch = request.lease_epoch
        self.task_type = request.task_type
        self.payload = dict(request.payload)
        self.checkpoint_data = dict(request.checkpoint or {})

    def _current_task(self) -> dict[str, Any]:
        task = task_runtime_client.get_task(self.task_id)
        if not isinstance(task, dict):
            raise task_runtime_client.TaskRuntimeUnavailable(
                "Task Runtime could not verify the Knowledge task lease."
            )
        return task

    def assert_current(
        self,
        connection=None,
        *,
        expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        task = self._current_task()
        owner = task.get("worker_id", task.get("lease_owner"))
        if (
            task.get("status") != "running"
            or str(owner or "") != self.worker_id
            or int(task.get("lease_epoch") or 0) != self.lease_epoch
        ):
            raise KnowledgeTaskInterrupted("Knowledge task lease is no longer current.")
        if expected_task_type and task.get("task_type") != expected_task_type:
            raise KnowledgeTaskInterrupted("Knowledge task type changed during execution.")
        if expected_payload is not None and task.get("payload") != expected_payload:
            raise KnowledgeTaskInterrupted("Knowledge task payload changed during execution.")
        return task

    def checkpoint(self, checkpoint: dict[str, Any]) -> dict[str, Any]:
        result = task_runtime_client.save_checkpoint(
            self.task_id, self.worker_id, self.lease_epoch, checkpoint
        )
        self.checkpoint_data = dict(checkpoint)
        return result

    def control_status(self) -> str:
        status = str(self._current_task().get("status") or "")
        if status in {"cancelled", "paused"}:
            raise KnowledgeTaskInterrupted("Knowledge task was interrupted by Task Runtime.")
        return status

    @contextmanager
    def mutation_guard(
        self,
        *,
        expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ):
        def assert_current():
            return self.assert_current(
                expected_task_type=expected_task_type,
                expected_payload=expected_payload,
            )

        assert_current()
        try:
            yield assert_current
        finally:
            assert_current()


def configure_handler(
    *,
    sandbox_handler: Callable[..., dict[str, Any]],
    sandbox_consent_enabled: Callable[[], bool],
    fetch_public_document: Callable[..., Any],
    review_claim_against_source: Callable[..., Any],
    verify_live_source_excerpt: Callable[[str, str], str] | None = None,
) -> Callable[..., dict[str, Any]] | None:
    """Compose Knowledge verification from explicit Host service ports."""
    global _handler
    globals()["sandbox_consent_enabled"] = sandbox_consent_enabled
    globals()["fetch_public_document"] = fetch_public_document
    globals()["review_claim_against_source"] = review_claim_against_source
    if sandbox_handler is None:
        _handler = None
        return None
    if verify_live_source_excerpt is not None:
        globals()["_verify_live_source_excerpt"] = verify_live_source_excerpt
    _handler = _build_handler(sandbox_handler)
    return _handler


def handler_from_environment(sandbox_handler=None):
    """Return the configured module-owned handler; Host ports are injected once at bootstrap."""
    return _handler


@router.post("/execute")
def execute_knowledge_task(request: KnowledgeTaskExecutionRequest) -> dict[str, Any]:
    if request.contract_version != 1:
        raise HTTPException(status_code=422, detail="Unsupported Knowledge task contract version.")
    if request.task_type != verification.FACTUAL_VERIFY_TASK_TYPE:
        raise HTTPException(status_code=422, detail="Task type is not handled by Knowledge.")
    if _handler is None:
        raise HTTPException(status_code=503, detail="Knowledge verification task handler is not configured.")
    context = RemoteTaskContext(request)
    try:
        result = _handler(request.payload, request.checkpoint, context)
    except KnowledgeTaskInterrupted as exc:
        raise HTTPException(
            status_code=409,
            detail={"error_code": "task_interrupted", "contract_version": 1},
        ) from exc
    except task_runtime_client.TaskRuntimeUnavailable as exc:
        raise HTTPException(status_code=503, detail="Task Runtime lease or checkpoint API is unavailable.") from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Knowledge verification dependency is unavailable.") from exc
    return {"contract_version": 1, "result": result}


__all__ = [
    "router",
    "KnowledgeTaskExecutionRequest",
    "RemoteTaskContext",
    "configure_handler",
    "handler_from_environment",
    "execute_knowledge_task",
    "FACTUAL_VERIFY_TASK_TYPE",
    "get_verification_candidate",
    "bounded_summary_json",
    "runtime_version",
    "validate_domain_test_harness",
    "validate_test_harness",
    "wrapped_harness",
    "_build_handler",
    "_verify_live_source_excerpt",
    "sandbox_consent_enabled",
    "fetch_public_document",
    "review_claim_against_source",
]
