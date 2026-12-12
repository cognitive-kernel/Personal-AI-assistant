"""Portable validation and execution contract for bounded research tasks.

The domain contract accepts internal application callbacks. The Research
application binds these to module-owned HTTP clients; no Host or sibling-module
implementation is imported here.
"""
from __future__ import annotations

import hashlib
from typing import Any, Callable

_ALLOWED_KEYS = {"message", "history", "conversation_id"}
_MAX_MESSAGE_CHARS = 12000
_MAX_HISTORY_ITEMS = 30
_MAX_HISTORY_ITEM_CHARS = 5000


class ResearchTaskValidationError(ValueError):
    """Invalid untrusted task input or conversation identity."""


def validate_payload(payload: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    if not isinstance(payload, dict) or set(payload) - _ALLOWED_KEYS:
        raise ResearchTaskValidationError("Research task payload contains unsupported fields.")
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip() or len(message) > _MAX_MESSAGE_CHARS:
        raise ResearchTaskValidationError("message must contain 1–12000 characters.")
    history = payload.get("history", [])
    if not isinstance(history, list) or len(history) > _MAX_HISTORY_ITEMS:
        raise ResearchTaskValidationError("history must be a list containing at most 30 messages.")
    normalized: list[dict[str, str]] = []
    for item in history:
        if not isinstance(item, dict) or set(item) != {"role", "content"}:
            raise ResearchTaskValidationError("Each history item must contain only role and content.")
        role, content = item.get("role"), item.get("content")
        if not isinstance(role, str) or role not in {"user", "assistant"}:
            raise ResearchTaskValidationError("History role must be user or assistant.")
        if not isinstance(content, str) or len(content) > _MAX_HISTORY_ITEM_CHARS:
            raise ResearchTaskValidationError("History content must be text up to 5000 characters.")
        normalized.append({"role": role, "content": content})
    return message, normalized


def run_research_task(
    payload: dict[str, Any],
    *,
    checkpoint: Callable[[dict[str, Any]], Any],
    answer: Callable[..., str],
    persist_reply: Callable[[int, str, dict[str, Any]], Any] | None = None,
) -> dict[str, Any]:
    """Run one validated task using only explicitly injected host capabilities."""
    message, history = validate_payload(payload)
    conversation_id = payload.get("conversation_id")
    if conversation_id is not None and (
        isinstance(conversation_id, bool)
        or not isinstance(conversation_id, int)
        or conversation_id < 1
    ):
        raise ResearchTaskValidationError("conversation_id must be a positive integer when provided.")
    message_hash = hashlib.sha256(message.encode("utf-8")).hexdigest()

    def save_phase(state: dict[str, Any]) -> None:
        if not isinstance(state, dict):
            state = {}
        # Checkpoints contain metadata and a digest, never raw user text.
        checkpoint({
            "phase": str(state.get("phase", "research")),
            "message_sha256": message_hash,
            **{
                key: state[key]
                for key in ("source_count", "review_passed")
                if key in state
            },
        })

    checkpoint({"phase": "research_task_started", "message_sha256": message_hash})
    reply = answer(message, history, checkpoint=save_phase)
    checkpoint({"phase": "research_task_completed", "message_sha256": message_hash})
    if not isinstance(reply, str) or not reply.strip():
        raise ResearchTaskValidationError("Research executor returned an empty response.")
    if conversation_id is not None and persist_reply is not None:
        persist_reply(conversation_id, reply, payload)
    return {"reply": reply, "message_sha256": message_hash}
