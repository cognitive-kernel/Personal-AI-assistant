"""Host compatibility adapter for Research task execution.

The Host worker still supplies the established (payload, checkpoint, context)
contract. The adapter delegates validation/execution to Research's public
contract and uses the Host-owned checkpoint callback, rather than pretending
the host TaskContext is a remote Task Runtime identity.
"""
from __future__ import annotations

from typing import Any

from app import chat_history, chat_research, ollama
from app.modules.research.api import (
    ResearchTaskValidationError,
    validate_payload as _validate_payload,
    run_research_task as _run_research_task,
)
from app.modules.task_runtime import (
    PermanentTaskError,
    RetryableTaskError,
    TaskInterrupted,
)

RESEARCH_TASK_TYPE = "research.answer"


def validate_payload(payload: dict[str, Any]):
    """Keep the Host validation import while using Research's public contract."""
    return _validate_payload(payload)


def handle_research_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
) -> dict[str, Any]:
    del checkpoint  # The current state is owned by TaskContext and is advanced below.
    save_checkpoint = getattr(context, "checkpoint", None)
    if not callable(save_checkpoint):
        raise PermanentTaskError("Research task requires a Host checkpoint-capable context.")

    try:
        return _run_research_task(
            payload,
            checkpoint=save_checkpoint,
            answer=chat_research.answer,
            persist_reply=lambda conversation_id, reply, _payload: (
                chat_history.append_assistant_message(
                    conversation_id,
                    reply,
                    task_id=getattr(context, "task_id", None),
                )
            ),
        )
    except ResearchTaskValidationError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except TaskInterrupted:
        raise
    except ollama.OllamaError as exc:
        if getattr(exc, "retryable", False):
            raise RetryableTaskError(
                "Research model request failed; retry may succeed."
            ) from exc
        raise PermanentTaskError(
            "Research model request failed due to configuration or policy."
        ) from exc
