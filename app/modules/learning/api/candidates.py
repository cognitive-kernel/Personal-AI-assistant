"""Versioned HTTP boundary for Learning-owned chat candidate staging."""
from __future__ import annotations

import hmac
import os
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from ..application import candidates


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


def create_router(
    *,
    require_client: Callable[..., Any],
    token_provider: Callable[[], str | None] | None = None,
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

    @router.post("/chat-candidates", status_code=201)
    def stage_chat_candidate(
        request: ChatCandidateRequest,
        x_contract_version: str = Header(default=""),
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if x_contract_version != "1" or request.version != 1:
            raise HTTPException(status_code=426, detail="Unsupported Learning contract version.")
        expected_token = get_token()
        if expected_token:
            supplied = authorization or ""
            expected = "Bearer " + expected_token
            if not hmac.compare_digest(supplied, expected):
                raise HTTPException(status_code=401, detail="Learning API authentication failed.")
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

    return router
