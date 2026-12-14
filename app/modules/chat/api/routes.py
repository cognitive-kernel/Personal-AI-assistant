"""Portable Chat HTTP API.

FastAPI is an optional transport dependency. Persistence and domain behavior
remain owned by this package; no Host or other module internals are imported.
"""
from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath

from typing import Any, Literal
from pathlib import Path
import hmac
import os
import sqlite3

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from ..application import audit, feedback, history

router = APIRouter()


def _require_chat_contract_version(version: str) -> None:
    if version != "1":
        raise HTTPException(status_code=426, detail="Unsupported Chat API contract.")

_CHAT_PACKAGE_ROOT = Path(__file__).resolve().parents[1]
_CHAT_UI_TEMPLATE = _CHAT_PACKAGE_ROOT / "templates" / "conversations.html"
_CHAT_UI_SCRIPT = _CHAT_PACKAGE_ROOT / "assets" / "ui" / "chat-conversations.js"
_CHAT_UI_STYLESHEET = _CHAT_PACKAGE_ROOT / "assets" / "ui" / "chat-conversations.css"


@router.get("/api/chat/v1/ui", response_class=HTMLResponse, include_in_schema=False)
def chat_module_ui() -> HTMLResponse:
    return HTMLResponse(_CHAT_UI_TEMPLATE.read_text(encoding="utf-8"))


@router.get("/api/chat/v1/ui.js", include_in_schema=False)
def chat_module_ui_script() -> FileResponse:
    return FileResponse(_CHAT_UI_SCRIPT, media_type="application/javascript")


@router.get("/api/chat/v1/ui.css", include_in_schema=False)
def chat_module_ui_stylesheet() -> FileResponse:
    return FileResponse(_CHAT_UI_STYLESHEET, media_type="text/css")


class ChatMessageCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: StrictStr = Field(min_length=1, max_length=200000)
    task_id: StrictInt | None = Field(default=None, ge=1)


class ChatConversationMessagesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: StrictInt = Field(ge=1)
    action: Literal["get", "append"]
    role: Literal["user", "assistant"] | None = None
    content: StrictStr | None = Field(default=None, min_length=1, max_length=200000)
    task_id: StrictInt | None = Field(default=None, ge=1)
    limit: StrictInt = Field(default=30, ge=1, le=100)


class ChatMessageFeedbackRequest(BaseModel):
    rating: StrictInt


@router.get("/api/chat/v1/conversations")
@router.get("/api/conversations", include_in_schema=False)
def list_chat_conversations(
    limit: int = Query(default=100, ge=1, le=500),
    x_contract_version: str = Header(default="1"),
) -> dict[str, Any]:
    _require_chat_contract_version(x_contract_version)
    return {"contract_version": 1, "conversations": history.list_conversations(limit=limit)}


@router.post("/api/chat/v1/conversations", status_code=201)
@router.post("/api/conversations", status_code=201, include_in_schema=False)
def create_chat_conversation(
    x_contract_version: str = Header(default="1"),
) -> dict[str, Any]:
    _require_chat_contract_version(x_contract_version)
    return {"contract_version": 1, "conversation": history.create_conversation()}


@router.delete("/api/chat/v1/conversations/{conversation_id}")
@router.delete("/api/conversations/{conversation_id}", include_in_schema=False)
def delete_chat_conversation(
    conversation_id: Annotated[int, ApiPath(ge=1)]otated[int, ApiPath(ge=1)],
    x_contract_version: str = Header(default="1"),
) -> dict[str, Any]:
    _require_chat_contract_version(x_contract_version)
    if not history.delete_conversation(conversation_id):
        raise HTTPException(status_code=404, detail="Chat conversation not found.")
    return {"contract_version": 1, "deleted": True, "conversation_id": conversation_id}


@router.post("/api/chat/v1/conversations/messages")
def chat_conversation_messages(
    request: ChatConversationMessagesRequest,
    x_contract_version: str = Header(default="1"),
) -> dict[str, Any]:
    """Fixed-path service contract for conversation reads and message appends."""
    _require_chat_contract_version(x_contract_version)
    if request.action == "get":
        if request.role is not None or request.content is not None or request.task_id is not None:
            raise HTTPException(status_code=422, detail="Conversation lookup contains append-only fields.")
        try:
            conversation = history.get_conversation(request.conversation_id)
            if conversation is None:
                raise HTTPException(status_code=404, detail="Chat conversation not found.")
            messages = history.list_messages(request.conversation_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Chat conversation not found.") from exc
        return {
            "contract_version": 1,
            "conversation": conversation,
            "messages": messages[-request.limit:],
        }
    if request.role is None or request.content is None:
        raise HTTPException(status_code=422, detail="Message role and content are required.")
    if request.role == "user" and request.task_id is not None:
        raise HTTPException(status_code=422, detail="User messages cannot carry a task ID.")
    try:
        if request.role == "user":
            message = history.append_user_message(request.conversation_id, request.content)
        else:
            message = history.append_assistant_message(
                request.conversation_id,
                request.content,
                task_id=request.task_id,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Chat conversation not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"contract_version": 1, "message": message}


@router.post("/api/chat/v1/conversations/{conversation_id}/messages", status_code=201)
@router.post("/api/conversations/{conversation_id}/messages", status_code=201, include_in_schema=False)
def append_chat_message(
    conversation_id: Annotated[int, ApiPath(ge=1)]otated[int, ApiPath(ge=1)],
    request: ChatMessageCreateRequest,
    x_contract_version: str = Header(default="1"),
) -> dict[str, Any]:
    _require_chat_contract_version(x_contract_version)
    try:
        if request.role == "user":
            if request.task_id is not None:
                raise HTTPException(status_code=422, detail="User messages cannot carry a task ID.")
            message = history.append_user_message(conversation_id, request.content)
        else:
            message = history.append_assistant_message(
                conversation_id,
                request.content,
                task_id=request.task_id,
            )
        return {"contract_version": 1, "message": message}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Chat conversation not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/chat/v1/conversations/{conversation_id}/messages")
@router.get("/api/conversations/{conversation_id}/messages", include_in_schema=False)
def list_chat_messages(
    conversation_id: Annotated[int, ApiPath(ge=1)]otated[int, ApiPath(ge=1)],
    x_contract_version: str = Header(default="1"),
) -> dict[str, Any]:
    _require_chat_contract_version(x_contract_version)
    try:
        conversation = history.get_conversation(conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Chat conversation not found.")
        return {
            "contract_version": 1,
            "conversation": conversation,
            "messages": history.list_messages(conversation_id),
        }
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Chat conversation not found.") from exc


@router.post("/api/chat/v1/conversations/{conversation_id}/messages/{message_id}/feedback")
@router.post("/api/conversations/{conversation_id}/messages/{message_id}/feedback", include_in_schema=False)
def set_chat_message_feedback(
    conversation_id: Annotated[int, ApiPath(ge=1)]otated[int, ApiPath(ge=1)],
    message_id: Annotated[int, ApiPath(ge=1)]otated[int, ApiPath(ge=1)],
    request: ChatMessageFeedbackRequest,
    x_contract_version: str = Header(default="1"),
) -> dict[str, Any]:
    _require_chat_contract_version(x_contract_version)
    try:
        return {
            "contract_version": 1,
            "feedback": feedback.set_message_feedback(
                conversation_id, message_id, request.rating
            )
        }
    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail="Message not found in this conversation.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class ChatResearchAuditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: StrictInt = Field(ge=1, le=1)
    question: StrictStr = Field(min_length=1, max_length=12000)
    answer: StrictStr = Field(max_length=12000)
    sources: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    review_status: Literal[
        "no_sources", "passed_model_assisted", "passed_model_assisted_after_repair",
        "needs_review", "review_unavailable", "generation_failed",
    ]
    review: dict[str, Any] | None = None
    memory: dict[str, Any] | None = None
    duration_ms: StrictInt = Field(default=0, ge=0, le=86_400_000)


@router.post("/api/chat/v1/research-audit", status_code=201)
def record_research_audit(
    request: ChatResearchAuditRequest,
    x_contract_version: str = Header(default=""),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    if x_contract_version != "1" or request.contract_version != 1:
        raise HTTPException(status_code=426, detail="Unsupported Chat research-audit contract.")
    expected_token = os.environ.get("CHAT_API_TOKEN", "").strip()
    if expected_token:
        supplied_token = (authorization or "").removeprefix("Bearer ").strip()
        if not hmac.compare_digest(supplied_token, expected_token):
            raise HTTPException(status_code=401, detail="Invalid Chat API token.")
    try:
        audit_id = audit.record_research_run(
            question=request.question,
            answer=request.answer,
            sources=request.sources,
            review_status=request.review_status,
            review=request.review,
            memory=request.memory,
            duration_ms=request.duration_ms,
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="Chat audit storage is unavailable.") from exc
    return {"contract_version": 1, "id": audit_id}
