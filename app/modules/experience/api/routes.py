"""Loopback-only API for user-curated, versioned learning experiences.

The API deliberately cannot mark an experience verified or submit test results.
Only a controlled runner may attach actual execution evidence and promote records.
"""
from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath

from typing import Any, Literal
from pathlib import Path
import hmac
import os

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field, StrictBool, StrictInt, StrictStr, ConfigDict, field_validator

from ..application import (
    service as experience,
    consent as experience_capture_consent,
    feedback as experience_feedback,
    source_checks as experience_source_checks,
    task_handlers as experience_tasks,
)
from ..infrastructure import http_clients, sandbox_client
from .security import require_loopback_client


task_manager = http_clients.task_runtime
sandbox_consent = sandbox_client
task_context_factory = http_clients.RemoteTaskContext


def _get_experience_status(experience_id: int) -> str:
    """Resolve status through the Experience-owned service boundary."""
    item = experience.get_experience(experience_id)
    return str(item["status"])


router = APIRouter(
    prefix="/api/experiences",
    tags=["experience-memory"],
    dependencies=[Depends(require_loopback_client)],
)


_UI_ASSET_ROOT = Path(__file__).resolve().parents[1] / "assets" / "ui"


@router.get("/ui.js", include_in_schema=False)
def experience_ui_script() -> FileResponse:
    return FileResponse(_UI_ASSET_ROOT / "experience.js", media_type="application/javascript")


@router.get("/ui/experience.html", response_class=HTMLResponse, include_in_schema=False)
def experience_ui_markup() -> HTMLResponse:
    return HTMLResponse((_UI_ASSET_ROOT / "experience.html").read_text(encoding="utf-8"))


@router.get("/tasks/{task_id}")
def get_experience_task(task_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    task = task_manager.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


@router.get("/failures/search")
def search_relevant_experience_failures(
    query: str = Query(min_length=1, max_length=300),
    limit: int = Query(default=3, ge=1, le=3),
) -> dict[str, Any]:
    """Return bounded failed-experience warnings through a versioned external contract."""
    try:
        items = experience.search_relevant_failures(query, limit=limit)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail="Invalid experience search request.") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience search is unavailable.") from exc
    if not isinstance(items, list) or len(items) > limit:
        raise HTTPException(status_code=502, detail="Experience search returned an invalid response.")
    return {"contract_version": 1, "items": items}


EditableStatus = Literal[
    "identified",
    "researching",
    "ready_to_test",
    "testing",
    "failed",
    "needs_review",
]


class HypothesisProposalRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=300)
    problem: str = Field(min_length=1, max_length=10000)
    max_candidates: StrictInt = Field(default=3, ge=1, le=3)

    model_config = ConfigDict(extra="forbid")


class RetainedKnowledgeHypothesisRequest(BaseModel):
    knowledge_id: StrictInt = Field(ge=1)
    problem: str = Field(min_length=1, max_length=6000)
    max_candidates: StrictInt = Field(default=3, ge=1, le=3)

    model_config = ConfigDict(extra="forbid")


class ExperienceCreateRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=300)
    problem: str = Field(min_length=1, max_length=10000)
    hypothesis: str = Field(default="", max_length=5000)

    model_config = ConfigDict(extra="forbid")


class FailureWarningTaskRequest(BaseModel):
    task_id: StrictInt = Field(ge=1)
    worker_id: str = Field(min_length=1, max_length=200)
    lease_epoch: StrictInt = Field(ge=1)
    expected_task_type: str = Field(min_length=1, max_length=200)
    expected_payload: dict[str, Any]

    model_config = ConfigDict(extra="forbid")


class FailureWarningRequest(BaseModel):
    contract_version: Literal[1]
    topic: str = Field(min_length=1, max_length=300)
    problem: str = Field(min_length=1, max_length=10000)
    hypothesis: str = Field(default="", max_length=5000)
    status: Literal["failed"]
    test_plan: list[dict[str, Any]] = Field(max_length=50)
    test_results: list[dict[str, Any]] = Field(max_length=50)
    takeaway: str = Field(default="", max_length=10000)
    related_knowledge_id: StrictInt | None = Field(default=None, ge=1)
    related_consensus_id: StrictInt | None = Field(default=None, ge=1)
    failure_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    task: FailureWarningTaskRequest | None = None

    model_config = ConfigDict(extra="forbid")


class ExperienceUpdateRequest(BaseModel):
    status: EditableStatus | None = None
    source_evidence: list[dict[str, Any]] | None = Field(default=None, max_length=50)
    test_plan: list[dict[str, Any]] | None = Field(default=None, max_length=50)
    takeaway: str | None = Field(default=None, max_length=10000)

    # In particular, callers cannot smuggle test_results or the internal
    # _controlled_run switch through the public HTTP boundary.
    model_config = ConfigDict(extra="forbid")


class ExperienceAutoCaptureConsentRequest(BaseModel):
    confirm: StrictBool

    model_config = ConfigDict(extra="forbid")


class ExperienceSourceRefreshRequest(BaseModel):
    confirm: StrictBool

    model_config = ConfigDict(extra="forbid")


class ExperienceFeedbackRequest(BaseModel):
    rating: Literal[-1, 1]

    @field_validator("rating", mode="before")
    @classmethod
    def reject_coercive_rating(cls, value: Any) -> Any:
        if type(value) is not int or value not in (-1, 1):
            raise ValueError("rating must be the integer -1 or 1.")
        return value

    model_config = ConfigDict(extra="forbid")


@router.post("/failure-warnings")
def create_failure_warning(request: FailureWarningRequest) -> dict[str, Any]:
    """Versioned Learning-to-Experience write contract; this endpoint cannot promote records."""
    task_context = None
    expected_task_type = None
    expected_payload = None
    if request.task is not None:
        if task_context_factory is None:
            raise HTTPException(status_code=503, detail="Task ownership validation is not configured.")
        try:
            task_context = task_context_factory(
                request.task.task_id, request.task.worker_id, request.task.lease_epoch
            )
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Task lease identity is invalid.") from exc
        expected_task_type = request.task.expected_task_type
        expected_payload = request.task.expected_payload
    try:
        record, created = experience.create_failure_warning_if_missing(
            request.topic, request.problem, request.hypothesis,
            test_plan=request.test_plan, test_results=request.test_results,
            takeaway=request.takeaway,
            related_knowledge_id=request.related_knowledge_id,
            related_consensus_id=request.related_consensus_id,
            task_context=task_context,
            expected_task_type=expected_task_type,
            expected_payload=expected_payload,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Related Learning candidate was not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Learning failure warning was rejected.") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience warning storage is unavailable.") from exc
    return {
        "contract_version": 1,
        "experience_id": int(record["id"]),
        "created": created,
        "failure_sha256": request.failure_sha256,
    }


@router.get("/auto-capture/consent")
def get_auto_capture_consent() -> dict[str, Any]:
    try:
        return {"consent": experience_capture_consent.get_consent()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience capture consent storage is unavailable.") from exc


@router.post("/auto-capture/consent")
def grant_auto_capture_consent(
    request: ExperienceAutoCaptureConsentRequest,
) -> dict[str, Any]:
    if request.confirm is not True:
        raise HTTPException(status_code=422, detail="Explicit consent confirmation is required.")
    try:
        return {"consent": experience_capture_consent.grant_consent()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience capture consent could not be stored.") from exc


@router.delete("/auto-capture/consent")
def revoke_auto_capture_consent() -> dict[str, Any]:
    try:
        return {"consent": experience_capture_consent.revoke_consent()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience capture consent could not be revoked.") from exc


@router.get("")
def list_experiences(
    topic: str | None = Query(default=None, max_length=300),
    experience_status: EditableStatus | Literal["verified"] | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    try:
        items = experience.list_experiences(topic=topic, status=experience_status, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"items": items, "count": len(items)}


@router.get("/search")
def search_experiences(
    query: str = Query(min_length=1, max_length=3000),
    limit: int = Query(default=5, ge=1, le=10),
) -> dict[str, Any]:
    try:
        verified = experience.search_relevant_experiences(query, limit=limit)
        warnings = experience.search_relevant_failures(query, limit=min(3, limit))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience memory search is unavailable.") from exc
    return {"verified": verified, "warnings": warnings}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_experience(request: ExperienceCreateRequest) -> dict[str, Any]:
    try:
        item = experience.create_experience(request.topic, request.problem, request.hypothesis)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"experience": item}


class ExperienceTestRunRequest(BaseModel):
    confirm: StrictBool
    test_name: str = Field(min_length=1, max_length=300)
    source_code: str = Field(min_length=1, max_length=65536)
    timeout_seconds: StrictInt = Field(default=10, ge=1, le=120)
    max_output_bytes: StrictInt = Field(default=32768, ge=1, le=65536)

    model_config = ConfigDict(extra="forbid")



class ExperienceTaskExecutionRequest(BaseModel):
    contract_version: StrictInt = Field(ge=1, le=1)
    task_type: StrictStr = Field(min_length=1, max_length=100)
    task_id: StrictInt = Field(ge=1)
    worker_id: StrictStr = Field(min_length=1, max_length=200)
    lease_epoch: StrictInt = Field(ge=1)
    payload: dict[str, Any]
    checkpoint: dict[str, Any] | None = None

    model_config = ConfigDict(extra="forbid")


@router.post("/{experience_id}/run-test", status_code=status.HTTP_202_ACCEPTED)
def queue_experience_test(
    experience_id: Annotated[int, ApiPath(ge=1)],
    request: ExperienceTestRunRequest,
) -> dict[str, Any]:
    if request.confirm is not True:
        raise HTTPException(status_code=422, detail="Explicit confirmation to execute this test harness is required.")
    try:
        item = experience.get_experience(experience_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    if item.get("status") == "verified":
        raise HTTPException(status_code=409, detail="Verified experiences are immutable; create a new experience to retest.")
    if not item.get("source_evidence"):
        raise HTTPException(status_code=409, detail="Experience needs source evidence before a test can run.")
    if not item.get("test_plan"):
        raise HTTPException(status_code=409, detail="Experience needs a test plan before a test can run.")
    if not any(
        isinstance(entry, dict)
        and isinstance(entry.get("test"), str)
        and entry["test"].strip() == request.test_name.strip()
        for entry in item["test_plan"]
    ):
        raise HTTPException(status_code=422, detail="test_name must exactly match an item in the saved test plan.")
    try:
        experience_tasks.validate_test_harness(request.source_code)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not sandbox_consent.is_enabled():
        raise HTTPException(status_code=409, detail="Sandbox execution requires explicit, current user consent.")
    try:
        configured_handler = experience_tasks.handler_from_environment()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail="The controlled sandbox runner is misconfigured.") from exc
    if configured_handler is None:
        raise HTTPException(status_code=503, detail="The controlled sandbox runner is not configured.")
    try:
        task = task_manager.create_task(
            experience_tasks.EXPERIENCE_TEST_TASK_TYPE,
            {
                "experience_id": experience_id,
                "test_name": request.test_name.strip(),
                "source_code": request.source_code,
                "timeout_seconds": request.timeout_seconds,
                "max_output_bytes": request.max_output_bytes,
            },
            priority=5,
            max_attempts=1,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience test could not be queued.") from exc
    return {
        "task": task,
        "message": "Controlled test queued. Verification depends on the actual sandbox result and saved source/test evidence.",
    }


@router.post("/{experience_id}/feedback")
def set_experience_feedback(
    experience_id: Annotated[int, ApiPath(ge=1)],
    request: ExperienceFeedbackRequest,
) -> dict[str, Any]:
    try:
        feedback = experience_feedback.set_feedback(
            experience_id, request.rating,
            get_experience_status=_get_experience_status,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"feedback": feedback, "changes_verification": False}


@router.get("/{experience_id}/feedback")
def get_experience_feedback(experience_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        item = experience.get_experience(experience_id)
        feedback = experience_feedback.get_feedback_map([experience_id]).get(experience_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    return {"experience_id": experience_id, "feedback": feedback, "status": item.get("status")}


@router.delete("/{experience_id}/feedback")
def delete_experience_feedback(experience_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        deleted = experience_feedback.delete_feedback(
            experience_id, get_experience_status=_get_experience_status
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    return {"experience_id": experience_id, "deleted": deleted}


@router.post("/{experience_id}/refresh-sources")
def refresh_experience_sources(
    experience_id: Annotated[int, ApiPath(ge=1)],
    request: ExperienceSourceRefreshRequest,
) -> dict[str, Any]:
    if request.confirm is not True:
        raise HTTPException(status_code=422, detail="Explicit confirmation to fetch saved source URLs is required.")
    try:
        return experience_source_checks.refresh_experience_sources(experience_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience source revalidation could not be completed.") from exc


@router.get("/{experience_id}/source-checks")
def get_experience_source_checks(
    experience_id: Annotated[int, ApiPath(ge=1)],
    limit: int = Query(default=30, ge=1, le=100),
) -> dict[str, Any]:
    try:
        experience.get_experience(experience_id)
        checks = experience_source_checks.list_source_checks(experience_id, limit=limit)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Experience source-check history is unavailable.") from exc
    return {"experience_id": experience_id, "checks": checks, "count": len(checks)}


@router.get("/{experience_id}/evolution")
def get_experience_evolution(experience_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return experience.list_experience_evolution(experience_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="Experience history is invalid and requires review.") from exc


@router.get("/{experience_id}/versions")
def get_experience_versions(experience_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        versions = experience.list_experience_versions(experience_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    return {"experience_id": experience_id, "versions": versions}


@router.post("/from-retained-knowledge/hypotheses", status_code=status.HTTP_201_CREATED)
def propose_experience_hypotheses_from_retained_knowledge(
    request: RetainedKnowledgeHypothesisRequest,
) -> dict[str, Any]:
    try:
        items = experience.propose_hypotheses_from_retained_knowledge(
            request.knowledge_id, request.problem, max_candidates=request.max_candidates
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Retained knowledge item not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "items": items,
        "count": len(items),
        "source_knowledge_id": request.knowledge_id,
        "experience_learning_started_after_knowledge_validation": True,
    }


@router.post("/hypotheses/propose", status_code=status.HTTP_201_CREATED)
def propose_hypotheses(request: HypothesisProposalRequest) -> dict[str, Any]:
    """Create reviewable hypothesis drafts; generated output is never treated as evidence."""
    try:
        items = experience.propose_hypotheses(
            request.topic,
            request.problem,
            max_candidates=request.max_candidates,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Hypothesis proposals could not be generated.") from exc
    return {
        "items": items,
        "count": len(items),
        "status": "draft_only",
        "verification_required": True,
    }


@router.get("/{experience_id}")
def get_experience(experience_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        item = experience.get_experience(experience_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    return {"experience": item}


@router.patch("/{experience_id}")
def update_experience(
    experience_id: Annotated[int, ApiPath(ge=1)],
    request: ExperienceUpdateRequest,
) -> dict[str, Any]:
    changes = (
        request.model_dump(exclude_unset=True)
        if hasattr(request, "model_dump")
        else request.dict(exclude_unset=True)
    )
    if not changes or all(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="At least one editable field is required.")
    try:
        item = experience.update_experience(experience_id, **changes)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Experience not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409 if "controlled experience runner" in str(exc) else 422, detail=str(exc)) from exc
    return {"experience": item}


def require_experience_v1(
    x_contract_version: str = Header(default=""),
    authorization: str | None = Header(default=None),
) -> None:
    if x_contract_version != "1":
        raise HTTPException(status_code=426, detail="Unsupported Experience API contract.")
    expected_token = os.environ.get("EXPERIENCE_API_TOKEN", "").strip()
    if expected_token:
        supplied_token = (authorization or "").removeprefix("Bearer ").strip()
        if not hmac.compare_digest(supplied_token, expected_token):
            raise HTTPException(status_code=401, detail="Invalid Experience API token.")


experience_v1_router = APIRouter(
    prefix="/api/experience/v1",
    tags=["experience-v1"],
    dependencies=[Depends(require_loopback_client), Depends(require_experience_v1)],
)


@experience_v1_router.post("/tasks/execute")
def execute_experience_task(request: ExperienceTaskExecutionRequest) -> dict[str, Any]:
    """Versioned Task Runtime worker endpoint using primitive lease identity only."""
    from ..infrastructure import http_clients as _clients, sandbox_client as _sandbox

    if request.contract_version != 1:
        raise HTTPException(status_code=422, detail="Unsupported Experience task contract version.")
    if request.task_type != experience_tasks.EXPERIENCE_TEST_TASK_TYPE:
        raise HTTPException(status_code=422, detail="Task type is not handled by Experience.")
    try:
        result = experience_tasks.handle_experience_test_task(
            request.payload,
            request.checkpoint,
            task_id=request.task_id,
            worker_id=request.worker_id,
            lease_epoch=request.lease_epoch,
        )
    except _clients.TaskInterrupted as exc:
        raise HTTPException(
            status_code=409,
            detail={"error_code": "task_interrupted", "contract_version": 1},
        ) from exc
    except _clients.TaskRuntimeUnavailable as exc:
        raise HTTPException(status_code=503, detail="Task Runtime lease or checkpoint API is unavailable.") from exc
    except (_sandbox.SandboxUnavailable, _clients.ResearchUnavailable) as exc:
        raise HTTPException(status_code=503, detail="Experience optional execution dependency is unavailable.") from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Experience task execution is temporarily unavailable.") from exc
    return {"contract_version": 1, "result": result}


@experience_v1_router.get("/experiences/search")
def v1_search_experiences(
    query: str = Query(min_length=1, max_length=4000),
    limit: int = Query(default=3, ge=1, le=20),
) -> dict[str, Any]:
    return search_experiences(query, limit)


@experience_v1_router.get("/failures/search")
def v1_search_experience_failures(
    query: str = Query(min_length=1, max_length=4000),
    limit: int = Query(default=3, ge=1, le=20),
) -> dict[str, Any]:
    return search_relevant_experience_failures(query, limit)


@experience_v1_router.get("/experiences")
def v1_list_experiences(
    topic: str | None = Query(default=None, max_length=300),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    return list_experiences(topic, limit)


@experience_v1_router.post("/experiences", status_code=status.HTTP_201_CREATED)
def v1_create_experience(request: ExperienceCreateRequest) -> dict[str, Any]:
    return create_experience(request)


@experience_v1_router.get("/experiences/{experience_id}")
def v1_get_experience(experience_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return get_experience(experience_id)


@experience_v1_router.patch("/experiences/{experience_id}")
def v1_update_experience(
    experience_id: Annotated[int, ApiPath(ge=1)],
    request: ExperienceUpdateRequest,
) -> dict[str, Any]:
    return update_experience(experience_id, request)


@experience_v1_router.get("/consent")
def v1_get_auto_capture_consent() -> dict[str, Any]:
    return get_auto_capture_consent()
