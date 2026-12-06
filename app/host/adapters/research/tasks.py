"""Host composition adapter for the portable bounded Research task contract."""
from __future__ import annotations

from typing import Any

from .... import chat_history, chat_research, ollama
from ....task_worker import PermanentTaskError, RetryableTaskError, TaskContext
from ....modules.research import task_contracts

RESEARCH_TASK_TYPE = "research.answer"

validate_payload = task_contracts.validate_payload



def _persist_research_reply(
    conversation_id: int,
    reply: str,
    task_payload: dict[str, Any],
    context: TaskContext,
) -> dict[str, Any] | None:
    # Validate Task Runtime ownership in Host composition; Chat receives only
    # the task ID and message data, never a TaskContext object.
    context.assert_current(
        expected_task_type=RESEARCH_TASK_TYPE,
        expected_payload=task_payload,
    )
    return chat_history.append_assistant_message(
        conversation_id,
        reply,
        task_id=context.task_id,
    )


def handle_research_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: TaskContext,
) -> dict[str, Any]:
    try:
        return task_contracts.run_research_task(
            payload,
            checkpoint=context.checkpoint,
            answer=chat_research.answer,
            persist_reply=lambda conversation_id, reply, task_payload: (
                _persist_research_reply(
                    conversation_id, reply, task_payload, context
                )
            ),
        )
    except task_contracts.ResearchTaskValidationError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except ollama.OllamaError as exc:
        if exc.retryable:
            raise RetryableTaskError(
                "Research model request failed; retry may succeed."
            ) from exc
        raise PermanentTaskError(
            "Research model configuration or policy is invalid."
        ) from exc
