"""Portable self-improvement proposal routes with injected service and auth ports."""
from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath

from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool


class ProposalCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    rationale: str = Field(min_length=1, max_length=4000)
    patch: str = Field(min_length=1, max_length=262144)
    model_config = ConfigDict(extra="forbid")


class ExplicitConfirmation(BaseModel):
    confirm: StrictBool
    model_config = ConfigDict(extra="forbid")


class RejectProposalRequest(ExplicitConfirmation):
    reason: str = Field(default="", max_length=1000)


def create_self_improvement_router(
    *,
    service: Any,
    require_client: Callable[..., Any],
    proposal_error: type[BaseException],
) -> APIRouter:
    """Compose the HTTP API without importing Host, Sandbox or GitHub adapters."""
    required_methods = (
        "list_proposals", "create_proposal", "get_proposal", "proposal_events",
        "validate_proposal", "static_check_proposal", "approve_for_pr",
        "open_review_pull_request", "open_rollback_pull_request", "reject_proposal",
    )
    if any(not callable(getattr(service, name, None)) for name in required_methods):
        raise ValueError("Self-improvement service port is incomplete.")
    if not callable(require_client):
        raise ValueError("Self-improvement authentication port must be callable.")
    if not isinstance(proposal_error, type) or not issubclass(proposal_error, BaseException):
        raise ValueError("proposal_error must be an exception type.")

    router = APIRouter(
        prefix="/api/self-improvement",
        tags=["self-improvement"],
        dependencies=[Depends(require_client)],
    )

    def _proposal_error(exc: Exception) -> None:
        if isinstance(exc, KeyError):
            raise HTTPException(
                status_code=404, detail="Self-improvement proposal not found."
            ) from exc
        if isinstance(exc, proposal_error):
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        raise HTTPException(
            status_code=400, detail="Self-improvement proposal request was invalid."
        ) from exc

    @router.get("/proposals")
    def list_proposals(limit: int = Query(default=50, ge=1, le=100)) -> dict[str, Any]:
        try:
            return {"proposals": service.list_proposals(limit)}
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.post("/proposals", status_code=201)
    def create_proposal(request: ProposalCreateRequest) -> dict[str, Any]:
        try:
            proposal = service.create_proposal(request.title, request.rationale, request.patch)
            return {"proposal": proposal}
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.get("/proposals/{proposal_id}")
    def get_proposal(proposal_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
        try:
            proposal = service.get_proposal(proposal_id)
            if proposal is None:
                raise HTTPException(status_code=404, detail="Self-improvement proposal not found.")
            return {"proposal": proposal}
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.get("/proposals/{proposal_id}/events")
    def get_proposal_events(proposal_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
        try:
            return {"events": service.proposal_events(proposal_id)}
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.post("/proposals/{proposal_id}/validate")
    def validate_proposal(proposal_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
        try:
            return {"proposal": service.validate_proposal(proposal_id)}
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.post("/proposals/{proposal_id}/static-check")
    def static_check_proposal(
        proposal_id: Annotated[int, ApiPath(ge=1)], request: ExplicitConfirmation
    ) -> dict[str, Any]:
        try:
            return {
                "proposal": service.static_check_proposal(
                    proposal_id, confirm=request.confirm
                )
            }
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.post("/proposals/{proposal_id}/approve")
    def approve_proposal(proposal_id: Annotated[int, ApiPath(ge=1)], request: ExplicitConfirmation) -> dict[str, Any]:
        try:
            return {
                "proposal": service.approve_for_pr(
                    proposal_id, confirm=request.confirm
                )
            }
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.post("/proposals/{proposal_id}/open-pr")
    def open_proposal_pull_request(
        proposal_id: Annotated[int, ApiPath(ge=1)], request: ExplicitConfirmation
    ) -> dict[str, Any]:
        try:
            return {
                "pull_request": service.open_review_pull_request(
                    proposal_id, confirm=request.confirm
                )
            }
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.post("/proposals/{proposal_id}/rollback-pr")
    def open_proposal_rollback_pull_request(
        proposal_id: Annotated[int, ApiPath(ge=1)], request: ExplicitConfirmation
    ) -> dict[str, Any]:
        try:
            return {
                "rollback_pull_request": service.open_rollback_pull_request(
                    proposal_id, confirm=request.confirm
                )
            }
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    @router.post("/proposals/{proposal_id}/reject")
    def reject_proposal(
        proposal_id: Annotated[int, ApiPath(ge=1)], request: RejectProposalRequest
    ) -> dict[str, Any]:
        try:
            return {
                "proposal": service.reject_proposal(
                    proposal_id, confirm=request.confirm, reason=request.reason
                )
            }
        except (proposal_error, KeyError) as exc:
            _proposal_error(exc)

    return router


__all__ = [
    "ProposalCreateRequest", "ExplicitConfirmation", "RejectProposalRequest",
    "create_self_improvement_router",
]
