"""Portable Cloud Resources HTTP routes with service and authentication ports injected."""
from __future__ import annotations
import sqlite3
from typing import Any, Callable
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, StrictBool, StrictStr

class ResourcePlanningRequest(BaseModel):
    min_cpu_count: Any = 1
    min_memory_gib: Any = 0
    require_gpu: StrictBool = False
    gpu_models: list[StrictStr] = Field(default_factory=list, max_length=20)
    allowed_provider_domains: list[StrictStr] = Field(default_factory=list, max_length=100)

class ManualCandidateRequest(BaseModel):
    source_url: StrictStr = Field(min_length=1, max_length=2048)
    title: StrictStr = Field(min_length=1, max_length=300)
    description: StrictStr = Field(min_length=1, max_length=4000)

class CandidateReviewRequest(BaseModel):
    expected_content_sha256: str = Field(min_length=64, max_length=64)
    review_status: str = Field(min_length=1, max_length=20)
    availability_status: str = Field(default="unknown", min_length=1, max_length=30)
    quota: dict[str, Any] = Field(default_factory=dict)
    terms_url: str | None = Field(default=None, max_length=2048)

class ClaimReviewRequest(BaseModel):
    expected_source_content_sha256: str = Field(min_length=64, max_length=64)
    review_status: str = Field(min_length=1, max_length=20)

def create_cloud_resources_router(*, resource_service: Any, planner: Any,
    require_client: Callable[..., Any], resource_error: type[BaseException],
    not_found_error: type[BaseException], conflict_error: type[BaseException],
    planning_error: type[BaseException]) -> APIRouter:
    """Create discovery/review/planning routes without importing Host or Cloud Quota."""
    required = ("latest_discovery_run", "list_candidates", "enqueue_discovery_task",
        "list_resource_selection_plans", "get_resource_selection_plan",
        "save_resource_selection_plan", "add_manual_candidate", "delete_candidate",
        "review_candidate", "review_claim")
    if any(not callable(getattr(resource_service, name, None)) for name in required):
        raise ValueError("Cloud Resources service port is incomplete.")
    if not callable(getattr(planner, "build_selection_plan", None)):
        raise ValueError("Cloud Resources planner port is incomplete.")
    if not callable(require_client):
        raise ValueError("Cloud Resources authentication port must be callable.")
    for name, error_type, parent in (
        ("resource_error", resource_error, BaseException),
        ("not_found_error", not_found_error, resource_error),
        ("conflict_error", conflict_error, resource_error),
        ("planning_error", planning_error, BaseException),
    ):
        if not isinstance(error_type, type) or not issubclass(error_type, parent):
            raise ValueError(f"{name} has an invalid exception type.")
    router = APIRouter(prefix="/api/cloud-resources", tags=["cloud-resources"],
        dependencies=[Depends(require_client)])

    @router.get("")
    def list_cloud_resources(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
        try:
            return {"latest_run": resource_service.latest_discovery_run(),
                    "candidates": resource_service.list_candidates(limit=limit)}
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Cloud resource discovery storage is unavailable.") from exc

    @router.post("/discover", status_code=status.HTTP_202_ACCEPTED)
    def request_cloud_discovery() -> dict[str, Any]:
        try:
            task = resource_service.enqueue_discovery_task(manual=True)
            return {"task": task, "message": "Cloud resource discovery queued; candidates remain unreviewed until verified."}
        except (OSError, RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=503, detail="Cloud resource discovery could not be queued.") from exc

    @router.get("/plans")
    def list_resource_selection_plans(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        try:
            return {"plans": resource_service.list_resource_selection_plans(limit=limit),
                    "execution_authorized": False, "remote_execution_enabled": False}
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Resource plan history is unavailable.") from exc

    @router.get("/plans/{plan_id}")
    def get_resource_selection_plan(plan_id: int) -> dict[str, Any]:
        try:
            return resource_service.get_resource_selection_plan(plan_id)
        except not_found_error as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Resource plan history is unavailable.") from exc

    @router.post("/plan")
    def plan_cloud_resource_selection(request: ResourcePlanningRequest) -> dict[str, Any]:
        try:
            candidates = resource_service.list_candidates(limit=500)
            plan = planner.build_selection_plan(candidates, {
                "min_cpu_count": request.min_cpu_count, "min_memory_gib": request.min_memory_gib,
                "require_gpu": request.require_gpu, "gpu_models": request.gpu_models,
                "allowed_provider_domains": request.allowed_provider_domains})
            return resource_service.save_resource_selection_plan(plan)
        except planning_error as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Cloud resource planning is unavailable.") from exc

    @router.post("/manual", status_code=status.HTTP_201_CREATED)
    def add_manual_cloud_resource(request: ManualCandidateRequest) -> dict[str, Any]:
        try:
            candidate = resource_service.add_manual_candidate(source_url=request.source_url,
                title=request.title, description=request.description)
            return {"candidate": candidate}
        except conflict_error as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (resource_error, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Manual cloud resource could not be saved.") from exc

    @router.delete("/{candidate_id}")
    def delete_cloud_resource(candidate_id: int) -> dict[str, Any]:
        try:
            return {"deleted": True, "candidate": resource_service.delete_candidate(candidate_id)}
        except not_found_error as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except conflict_error as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (resource_error, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Cloud resource could not be deleted.") from exc

    @router.patch("/{candidate_id}/review")
    def review_cloud_resource(candidate_id: int, request: CandidateReviewRequest) -> dict[str, Any]:
        try:
            candidate = resource_service.review_candidate(candidate_id,
                expected_content_sha256=request.expected_content_sha256,
                review_status=request.review_status, availability_status=request.availability_status,
                quota=request.quota, terms_url=request.terms_url)
            return {"candidate": candidate}
        except not_found_error as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except conflict_error as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (resource_error, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Cloud resource review storage is unavailable.") from exc

    @router.patch("/{candidate_id}/claims/{claim_id}/review")
    def review_cloud_resource_claim(candidate_id: int, claim_id: int,
        request: ClaimReviewRequest) -> dict[str, Any]:
        try:
            claim = resource_service.review_claim(candidate_id, claim_id,
                expected_source_content_sha256=request.expected_source_content_sha256,
                review_status=request.review_status)
            return {"claim": claim}
        except not_found_error as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except conflict_error as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (resource_error, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Cloud resource claim review storage is unavailable.") from exc
    return router

__all__ = ["ResourcePlanningRequest", "ManualCandidateRequest",
    "CandidateReviewRequest", "ClaimReviewRequest", "create_cloud_resources_router"]
