"""Versioned HTTP boundary for Learning-owned chat candidate staging and retrieval."""
from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath

import hmac
import os
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from ..application import candidates
from ..infrastructure import retained_knowledge
from ..infrastructure.legacy_candidates_migration import (
    migrate_legacy_chat_candidates as migrate_legacy_candidates,
)


class ChatCandidateRequest(BaseModel):
    version: StrictInt = Field(ge=1, le=1)
    conversation_id: StrictInt = Field(ge=1)
    message_id: StrictInt = Field(ge=1)
    user_message_id: StrictInt = Field(ge=1)
    task_id: StrictInt | None = Field(default=None, ge=1)
    user_query: StrictStr = Field(min_length=1, max_length=12000)
    answer: StrictStr = Field(min_length=1, max_length=200000)
    created_at: StrictStr = Field(min_length=1, max_length=40)
    model_config = ConfigDict(extra="forbid")


class ChatCandidateContextRequest(BaseModel):
    version: StrictInt = Field(ge=1, le=1)
    topic: StrictStr = Field(min_length=1, max_length=300)
    max_candidates: StrictInt = Field(default=3, ge=1, le=3)
    max_chars: StrictInt = Field(default=4000, ge=1000, le=4000)
    model_config = ConfigDict(extra="forbid")

class RetainedKnowledgeRequest(BaseModel):
    version: StrictInt = Field(ge=1, le=1)
    knowledge_id: StrictInt = Field(ge=1)
    model_config = ConfigDict(extra="forbid")


def create_router(
    *,
    require_client: Callable[..., Any],
    token_provider: Callable[[], str | None] | None = None,
    retained_knowledge_provider: Callable[[int], dict[str, Any] | None] | None = None,
) -> APIRouter:
    """Build the Learning HTTP boundary; no Host implementation is imported."""
    if not callable(require_client):
        raise TypeError("require_client must be callable.")
    get_token = token_provider or (lambda: os.getenv("LEARNING_API_TOKEN"))
    if not callable(get_token):
        raise TypeError("token_provider must be callable.")

    router = APIRouter(
        prefix="/api/learning/v1",
        tags=["learning-module-v1"],
        dependencies=[Depends(require_client)],
    )

    def authorize(version: int, header_version: str, authorization: str | None) -> None:
        if header_version != "1" or version != 1:
            raise HTTPException(status_code=426, detail="Unsupported Learning contract version.")
        expected_token = get_token()
        if expected_token and not hmac.compare_digest(
            authorization or "", "Bearer " + expected_token
        ):
            raise HTTPException(status_code=401, detail="Learning API authentication failed.")

    def retained_knowledge_response(
        knowledge_id: int,
        *,
        version: int,
        header_version: str,
        authorization: str | None,
    ) -> dict[str, Any]:
        authorize(version, header_version, authorization)
        if isinstance(knowledge_id, bool) or knowledge_id < 1:
            raise HTTPException(status_code=422, detail="knowledge_id must be a positive integer.")
        if not callable(retained_knowledge_provider):
            raise HTTPException(status_code=503, detail="Retained-knowledge capability is unavailable.")
        try:
            item = retained_knowledge_provider(knowledge_id)
        except (OSError, RuntimeError, ValueError, TypeError) as exc:
            raise HTTPException(status_code=503, detail="Retained-knowledge lookup is unavailable.") from exc
        if item is None:
            raise HTTPException(status_code=404, detail="Retained knowledge item was not found.")
        if (
            not isinstance(item, dict) or item.get("id") != knowledge_id
            or not isinstance(item.get("topic"), str) or not isinstance(item.get("content"), str)
            or not isinstance(item.get("version"), int) or isinstance(item.get("version"), bool)
            or not isinstance(item.get("status"), str)
        ):
            raise HTTPException(status_code=502, detail="Retained-knowledge provider returned an invalid record.")
        return {"contract_version": 1, "item": {
            "id": knowledge_id, "topic": item["topic"][:300],
            "content": item["content"][:12000], "version": item["version"],
            "status": item["status"][:80],
        }}

    @router.post("/chat-candidates", status_code=201)
    def stage_chat_candidate(
        request: ChatCandidateRequest,
        x_contract_version: str = Header(default=""),
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        authorize(request.version, x_contract_version, authorization)
        try:
            candidate = candidates.capture_chat_answer(
                conversation_id=request.conversation_id,
                message_id=request.message_id,
                user_message_id=request.user_message_id,
                task_id=request.task_id,
                user_query=request.user_query,
                answer=request.answer,
                created_at=request.created_at,
            )
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "contract_version": 1,
            "stored": candidate is not None,
            "candidate_id": int(candidate["id"]) if candidate is not None else None,
            "trust": "unverified" if candidate is not None else "not_stored",
        }

    @router.post("/chat-candidate-context")
    def get_chat_candidate_context(
        request: ChatCandidateContextRequest,
        x_contract_version: str = Header(default=""),
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        authorize(request.version, x_contract_version, authorization)
        try:
            result = candidates.relevant_chat_candidates(
                request.topic,
                max_candidates=request.max_candidates,
                max_chars=request.max_chars,
            )
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "contract_version": 1,
            "trust": "unverified",
            "items": result["items"],
            "matched_count": result["matched_count"],
            "has_more": result["has_more"],
        }


    @router.post("/retained-knowledge/get")
    def get_retained_knowledge_by_id(
        request: RetainedKnowledgeRequest,
        x_contract_version: str = Header(default=""),
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Fetch a retained record using a fixed path and a validated JSON identifier."""
        return retained_knowledge_response(
            request.knowledge_id,
            version=request.version,
            header_version=x_contract_version,
            authorization=authorization,
        )

    @router.get("/retained-knowledge/{knowledge_id}")
    def get_retained_knowledge(
        knowledge_id: Annotated[int, ApiPath(ge=1)],
        x_contract_version: str = Header(default=""),
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Backward-compatible path lookup for existing Learning API consumers."""
        return retained_knowledge_response(
            knowledge_id,
            version=1,
            header_version=x_contract_version,
            authorization=authorization,
        )

    return router



from ..infrastructure.database import connection as _learning_connection
from ..infrastructure.http_auth import require_loopback_client as _require_loopback_client


def _retained_knowledge_provider(knowledge_id: int):
    return retained_knowledge.get_retained_knowledge_item(
        knowledge_id, connection_factory=_learning_connection
    )


router = create_router(
    require_client=_require_loopback_client,
    token_provider=lambda: os.getenv("LEARNING_API_TOKEN"),
    retained_knowledge_provider=_retained_knowledge_provider,
)
