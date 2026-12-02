"""Versioned, optional integration events for Chat.

The Chat package exposes stable event contracts and never imports sibling
modules. Hosts may subscribe to these events and translate them into their
own integrations.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

CANDIDATE_EVENT_VERSION = 1


@dataclass(frozen=True, slots=True)
class CandidateStagingEvent:
    """Version 1 event describing an unverified assistant-answer observation."""

    version: int
    conversation_id: int
    message_id: int
    user_message_id: int
    task_id: int | None
    user_query: str
    answer: str
    created_at: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "CandidateStagingEvent":
        expected = {
            "conversation_id", "message_id", "user_message_id", "task_id",
            "user_query", "answer", "created_at",
        }
        if set(payload) != expected:
            raise ValueError("Candidate staging event payload fields do not match version 1.")
        for field in ("conversation_id", "message_id", "user_message_id"):
            value = payload[field]
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{field} must be a positive integer.")
        task_id = payload["task_id"]
        if task_id is not None and (
            isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1
        ):
            raise ValueError("task_id must be a positive integer or null.")
        for field in ("user_query", "answer", "created_at"):
            if not isinstance(payload[field], str):
                raise ValueError(f"{field} must be a string.")
        if len(payload["user_query"]) > 12000 or len(payload["answer"]) > 200000:
            raise ValueError("Candidate staging event exceeds its version 1 size limits.")
        if not payload["user_query"].strip() or not payload["answer"].strip():
            raise ValueError("Candidate staging event query and answer must not be empty.")
        return cls(version=CANDIDATE_EVENT_VERSION, **payload)


_candidate_sink: Callable[[CandidateStagingEvent], Any] | None = None


def configure_candidate_sink(
    callback: Callable[[CandidateStagingEvent], Any] | None,
) -> None:
    global _candidate_sink
    _candidate_sink = callback


def capture_candidate(**payload: Any) -> None:
    callback = _candidate_sink
    if callback is not None:
        callback(CandidateStagingEvent.from_payload(payload))
