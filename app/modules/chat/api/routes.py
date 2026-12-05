"""Portable Chat HTTP API.

FastAPI is an optional transport dependency. Persistence and domain behavior
remain owned by this package; no Host or other module internals are imported.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, StrictInt

from ..application import feedback, history

router = APIRouter()


class ChatMessageFeedbackRequest(BaseModel):
    rating: StrictInt


@router.get("/api/conversations")
def list_chat_conversations(
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    return {"conversations": history.list_conversations(limit=limit)}


@router.post("/api/conversations", status_code=201)
def create_chat_conversation() -> dict[str, Any]:
    return {"conversation": history.create_conversation()}


@router.delete("/api/conversations/{conversation_id}")
def delete_chat_conversation(conversation_id: int) -> dict[str, Any]:
    if not history.delete_conversation(conversation_id):
        raise HTTPException(status_code=404, detail="Chat conversation not found.")
    return {"deleted": True, "conversation_id": conversation_id}


@router.get("/api/conversations/{conversation_id}/messages")
def list_chat_messages(conversation_id: int) -> dict[str, Any]:
    try:
        conversation = history.get_conversation(conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Chat conversation not found.")
        return {
            "conversation": conversation,
            "messages": history.list_messages(conversation_id),
        }
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Chat conversation not found.") from exc


@router.post("/api/conversations/{conversation_id}/messages/{message_id}/feedback")
def set_chat_message_feedback(
    conversation_id: int,
    message_id: int,
    request: ChatMessageFeedbackRequest,
) -> dict[str, Any]:
    try:
        return {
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
