"""Loopback-only endpoints for queuing and inspecting candidate evidence review."""
from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath

import hashlib
import json
import sqlite3
from typing import Any, Callable, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool


class CandidateReviewRequest(BaseModel):
    confirm: StrictBool
    request_id: UUID
    query: str | None = Field(default=None, max_length=1000)
    web_mode: Literal["search", "disabled"] = "search"

    model_config = ConfigDict(extra="forbid")


class CandidateSandboxReviewRequest(BaseModel):
    confirm: StrictBool
    request_id: UUID

    model_config = ConfigDict(extra="forbid")


def _decode(value: str, field: str) -> Any:
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail=f"Stored review {field} is invalid.") from exc


def create_candidate_review_router(
    *,
    learning_connection: Callable[[], Any],
    require_client: Callable[..., Any],
    sandbox_status: Callable[[], dict[str, Any]],
    learning_candidate_channels: Any,
    enqueue_candidate_review: Callable[..., dict[str, Any]],
    enqueue_candidate_sandbox_review: Callable[..., dict[str, Any]],
):
    """Build candidate-review endpoints from explicit Learning and runtime ports."""
    ports = {
        "learning_connection": learning_connection,
        "require_client": require_client,
        "sandbox_status": sandbox_status,
        "learning_candidate_channels": learning_candidate_channels,
        "enqueue_candidate_review": enqueue_candidate_review,
        "enqueue_candidate_sandbox_review": enqueue_candidate_sandbox_review,
    }
    missing = [name for name, value in ports.items() if value is None]
    if missing:
        raise ValueError(f"Learning candidate review ports are incomplete: {', '.join(missing)}")
    if not callable(learning_connection) or not callable(require_client) or not callable(sandbox_status):
        raise ValueError("Learning candidate review requires database and authentication callables.")
    if not callable(enqueue_candidate_review) or not callable(enqueue_candidate_sandbox_review):
        raise ValueError("Learning candidate review task ports must be callable.")
    if not callable(getattr(learning_candidate_channels, "list_candidate_channel_runs", None)):
        raise ValueError("Learning candidate channel history port is incomplete.")
    router = APIRouter(
        prefix="/api/learning/candidates",
        tags=["learning-candidate-review"],
        dependencies=[Depends(require_client)],
    )

    @router.post("/{candidate_id}/review", status_code=202)
    def queue_candidate_review(candidate_id: Annotated[int, ApiPath(ge=1)], request: CandidateReviewRequest) -> dict[str, Any]:
        if request.confirm is not True:
            raise HTTPException(status_code=422, detail="Explicit confirmation to start evidence review is required.")
        if isinstance(candidate_id, bool) or candidate_id < 1:
            raise HTTPException(status_code=422, detail="candidate_id must be a positive integer.")
        try:
            with learning_connection() as connection:
                row = connection.execute(
                    """SELECT id, topic, content, content_sha256, status
                       FROM temporary_knowledge_candidates WHERE id=?""",
                    (candidate_id,),
                ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Learning candidate not found.")
            actual_hash = hashlib.sha256(str(row["content"]).encode("utf-8")).hexdigest()
            if actual_hash != str(row["content_sha256"]):
                raise HTTPException(status_code=409, detail="Candidate content hash mismatch; review is blocked.")
            if row["status"] != "awaiting_test":
                raise HTTPException(status_code=409, detail="Only temporary candidates awaiting tests can be reviewed.")
            query = (request.query or str(row["topic"])).strip()
            if not query or len(query) > 1000:
                raise HTTPException(status_code=422, detail="query must contain 1–1000 characters.")
            task = enqueue_candidate_review(
                candidate_id,
                content_sha256=actual_hash,
                query=query,
                web_mode=request.web_mode,
                request_id=str(request.request_id),
            )
            if (
                not isinstance(task, dict)
                or isinstance(task.get("id"), bool)
                or not isinstance(task.get("id"), int)
                or task["id"] < 1
            ):
                raise HTTPException(
                    status_code=503,
                    detail="Task Runtime is unavailable; candidate review was not queued.",
                )
            return {
                "candidate_id": candidate_id,
                "task_id": task["id"],
                "task_status": task["status"],
                "note": "Review runs in the durable background queue. Web and peer responses are not proof and do not promote knowledge.",
            }
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Candidate review could not be queued.") from exc
    
    
    @router.get("/{candidate_id}/review-history")
    def get_candidate_review_history(candidate_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
        if isinstance(candidate_id, bool) or candidate_id < 1:
            raise HTTPException(status_code=422, detail="candidate_id must be a positive integer.")
        try:
            with learning_connection() as connection:
                exists = connection.execute(
                    "SELECT 1 FROM temporary_knowledge_candidates WHERE id=?", (candidate_id,)
                ).fetchone()
                if exists is None:
                    raise HTTPException(status_code=404, detail="Learning candidate not found.")
                attempts = connection.execute(
                    """SELECT id, channel, status, provider, details_json, created_at
                       FROM knowledge_review_attempts WHERE candidate_id=?
                       ORDER BY id DESC LIMIT 50""",
                    (candidate_id,),
                ).fetchall()
                evidence = connection.execute(
                    """SELECT id, evidence_kind, source_url, source_title, source_sha256,
                              excerpt, reliability_note, fetched_at
                       FROM knowledge_review_evidence WHERE candidate_id=?
                       ORDER BY id DESC LIMIT 20""",
                    (candidate_id,),
                ).fetchall()
                peers = connection.execute(
                    """SELECT id, provider, model_name, prompt_version, stance, response,
                              citations_json, response_sha256, independence_note, created_at
                       FROM knowledge_peer_consultations WHERE candidate_id=?
                       ORDER BY id DESC LIMIT 10""",
                    (candidate_id,),
                ).fetchall()
            return {
                "candidate_id": candidate_id,
                "channel_runs": learning_candidate_channels.list_candidate_channel_runs(candidate_id),
                "attempts": [
                    {**dict(row), "details": _decode(row["details_json"], "attempt details")}
                    for row in attempts
                ],
                "evidence": [
                    {**dict(row), "excerpt": str(row["excerpt"])[:1200]}
                    for row in evidence
                ],
                "peer_consultations": [
                    {
                        "id": row["id"],
                        "provider": row["provider"],
                        "model_name": row["model_name"],
                        "prompt_version": row["prompt_version"],
                        "stance": row["stance"],
                        "response_excerpt": str(row["response"])[:2500],
                        "citations": _decode(row["citations_json"], "peer citations"),
                        "response_sha256": row["response_sha256"],
                        "independence_note": row["independence_note"],
                        "created_at": row["created_at"],
                    }
                    for row in peers
                ],
                "promoted": False,
            }
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=503, detail="Candidate channel history is invalid or unavailable.") from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Candidate review history is unavailable.") from exc
    
    
    @router.post("/{candidate_id}/sandbox-test", status_code=202)
    def queue_candidate_sandbox_review(
        candidate_id: Annotated[int, ApiPath(ge=1)], request: CandidateSandboxReviewRequest
    ) -> dict[str, Any]:
        if request.confirm is not True:
            raise HTTPException(status_code=422, detail="Explicit confirmation to execute candidate examples is required.")
        if isinstance(candidate_id, bool) or candidate_id < 1:
            raise HTTPException(status_code=422, detail="candidate_id must be a positive integer.")
        try:
            status = sandbox_status()
            if (
                not isinstance(status, dict)
                or status.get("available") is not True
                or status.get("consent_enabled") is not True
                or status.get("runtime_configured") is not True
                or status.get("execution_enabled") is not True
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Sandbox is unavailable, unconfigured, or lacks current explicit consent.",
                )
            with learning_connection() as connection:
                row = connection.execute(
                    """SELECT id, content, content_sha256, status, test_plan_json
                       FROM temporary_knowledge_candidates WHERE id=?""",
                    (candidate_id,),
                ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Learning candidate not found.")
            actual_hash = hashlib.sha256(str(row["content"]).encode("utf-8")).hexdigest()
            if actual_hash != str(row["content_sha256"]):
                raise HTTPException(status_code=409, detail="Candidate content hash mismatch; sandbox execution is blocked.")
            if row["status"] != "awaiting_test":
                raise HTTPException(status_code=409, detail="Only temporary candidates awaiting tests can be sandbox-reviewed.")
            try:
                plan = json.loads(row["test_plan_json"])
            except (TypeError, json.JSONDecodeError) as exc:
                raise HTTPException(status_code=503, detail="Stored candidate test plan is invalid.") from exc
            if (
                not isinstance(plan, dict)
                or plan.get("version") != 2
                or plan.get("oracle_reviewed") is not True
                or not isinstance(plan.get("tests"), list)
                or not 1 <= len(plan["tests"]) <= 3
            ):
                raise HTTPException(status_code=409, detail="A human-reviewed plan with 1–3 executable tests is required.")
            for test in plan["tests"]:
                if (
                    not isinstance(test, dict)
                    or not isinstance(test.get("python_test_code"), str)
                    or not test["python_test_code"].strip()
                    or "\x00" in test["python_test_code"]
                    or len(test["python_test_code"].encode("utf-8")) > 8192
                    or not isinstance(test.get("expected_stdout"), str)
                    or len(test["expected_stdout"]) > 1000
                ):
                    raise HTTPException(status_code=409, detail="Each sandbox test needs bounded Python code and expected stdout.")
            canonical_plan = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
            plan_hash = hashlib.sha256(canonical_plan.encode("utf-8")).hexdigest()
            task = enqueue_candidate_sandbox_review(
                candidate_id, content_sha256=actual_hash, test_plan_sha256=plan_hash,
                request_id=str(request.request_id)
            )
            if (
                not isinstance(task, dict)
                or isinstance(task.get("id"), bool)
                or not isinstance(task.get("id"), int)
                or task["id"] < 1
            ):
                raise HTTPException(
                    status_code=503,
                    detail="Task Runtime is unavailable; sandbox review was not queued.",
                )
            return {
                "candidate_id": candidate_id,
                "task_id": task["id"],
                "task_status": task["status"],
                "content_sha256": actual_hash,
                "test_plan_sha256": plan_hash,
                "promoted": False,
                "note": "Runs the human-reviewed test code and compares stdout exactly; it never promotes knowledge.",
            }
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Candidate sandbox review could not be queued.") from exc
    
    return router



def create_default_router():
    """Compose the public review API entirely from Learning-owned adapters."""
    from ..application import candidate_channels, review_tasks, review_channels
    from ..infrastructure import task_runtime_client
    from .security import require_loopback_client
    from . import sandbox_client

    def enqueue_review(candidate_id: int, **kwargs: Any) -> dict[str, Any]:
        return review_tasks.enqueue_candidate_review(
            candidate_id, **kwargs, task_runtime=task_runtime_client
        )

    def enqueue_sandbox_review(candidate_id: int, **kwargs: Any) -> dict[str, Any]:
        return review_tasks.enqueue_candidate_sandbox_review(
            candidate_id, **kwargs, task_runtime=task_runtime_client
        )

    return create_candidate_review_router(
        learning_connection=review_channels.learning_connection,
        require_client=require_loopback_client,
        sandbox_status=lambda: sandbox_client.execution_status(),
        learning_candidate_channels=candidate_channels,
        enqueue_candidate_review=enqueue_review,
        enqueue_candidate_sandbox_review=enqueue_sandbox_review,
    )


router = create_default_router()
