"""Research task execution bound to module-owned HTTP clients."""
from __future__ import annotations

from typing import Any

from .. import infrastructure
from .. import application
from ..domain import task_contracts
from ..infrastructure import chat_client, task_runtime_client


class ResearchTaskInterrupted(RuntimeError):
    """Task Runtime requested pause or cancellation at a safe checkpoint."""


def handle_research_task(
    payload: dict[str, Any],
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
) -> dict[str, Any]:
    """Run a Research task without receiving Host or sibling-module callbacks."""
    def checkpoint(value: dict[str, Any]) -> dict[str, Any]:
        saved = task_runtime_client.save_checkpoint(
            task_id,
            worker_id,
            lease_epoch,
            value,
        )
        if saved.get("status") in {"paused", "cancelled"}:
            raise ResearchTaskInterrupted(f"Research task {saved['status']} at checkpoint.")
        return saved

    def persist_reply(
        conversation_id: int,
        reply: str,
        _task_payload: dict[str, Any],
    ) -> dict[str, Any]:
        return chat_client.append_assistant_message(
            conversation_id,
            reply,
            task_id=task_id,
        )

    return task_contracts.run_research_task(
        payload,
        checkpoint=checkpoint,
        answer=application.chat.answer,
        persist_reply=persist_reply,
    )
