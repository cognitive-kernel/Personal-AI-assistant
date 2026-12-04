"""Learning-owned HTTP boundary for attributable multi-model reviewers."""
from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt


class ReviewerRunRequest(BaseModel):
    contract_version: StrictInt = 1
    reviewer_id: str = Field(min_length=3, max_length=300)
    prompt: str = Field(min_length=1, max_length=20000)
    system_prompt: str = Field(min_length=1, max_length=3000)

    model_config = ConfigDict(extra="forbid")


def create_review_router(
    *,
    review_adapters: Any,
    get_settings: Callable[[], dict[str, Any]],
    list_models: Callable[[], list[dict[str, Any]]],
    require_client: Callable[..., Any],
):
    if not callable(get_settings) or not callable(list_models) or not callable(require_client):
        raise ValueError("Learning review API requires settings, model-list and authentication ports.")
    if not callable(getattr(review_adapters, "list_reviewers", None)) or not callable(
        getattr(review_adapters, "run_reviewer", None)
    ):
        raise ValueError("Learning review adapter port is incomplete.")

    router = APIRouter(
        prefix="/api/learning/v1",
        tags=["learning-reviewers"],
        dependencies=[Depends(require_client)],
    )

    def _reviewers() -> list[dict[str, Any]]:
        try:
            values = review_adapters.list_reviewers(get_settings(), list_models())
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Learning review providers are unavailable.") from exc
        if not isinstance(values, list) or len(values) > 2:
            raise HTTPException(status_code=502, detail="Learning review provider list is invalid.")
        safe: list[dict[str, Any]] = []
        for item in values:
            if not isinstance(item, dict):
                continue
            fields = ("reviewer_id", "model_id", "digest", "provider_id", "model", "kind")
            if any(not isinstance(item.get(key), str) or not item[key].strip() for key in fields):
                continue
            safe.append({key: str(item[key])[:300] for key in fields})
        return safe

    @router.get("/reviewers")
    def list_reviewers() -> dict[str, Any]:
        return {"contract_version": 1, "reviewers": _reviewers()}

    @router.post("/reviewers/run")
    def run_reviewer(request: ReviewerRunRequest) -> dict[str, Any]:
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported Learning reviewer contract version.")
        reviewer = next(
            (item for item in _reviewers() if item["reviewer_id"] == request.reviewer_id),
            None,
        )
        if reviewer is None:
            raise HTTPException(status_code=404, detail="Configured reviewer is unavailable.")
        try:
            # Resolve the full provider configuration again on the server; clients
            # may choose only a reviewer_id, never an arbitrary provider endpoint.
            full_reviewer = next(
                item for item in review_adapters.list_reviewers(get_settings(), list_models())
                if isinstance(item, dict) and item.get("reviewer_id") == request.reviewer_id
            )
            result = review_adapters.run_reviewer(
                full_reviewer, request.prompt, system_prompt=request.system_prompt
            )
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Learning reviewer execution is unavailable.") from exc
        if not isinstance(result, dict):
            raise HTTPException(status_code=502, detail="Learning reviewer returned an invalid response.")
        required = ("content", "model", "provider_id", "digest", "model_id", "reviewer_id")
        if any(not isinstance(result.get(key), str) or not result[key].strip() for key in required):
            raise HTTPException(status_code=502, detail="Learning reviewer returned an incomplete identity.")
        if len(result["content"]) > 12000:
            raise HTTPException(status_code=502, detail="Learning reviewer response exceeded its limit.")
        usage = result.get("usage")
        if usage is not None and not isinstance(usage, dict):
            usage = None
        return {
            "contract_version": 1,
            "result": {
                key: result[key] for key in required
            } | {"usage": usage, "system_fingerprint": result.get("system_fingerprint")},
        }

    return router
