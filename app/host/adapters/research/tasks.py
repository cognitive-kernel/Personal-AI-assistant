"""Host composition adapter for the portable bounded Research task contract."""
from __future__ import annotations

from typing import Any

from .... import chat_history, chat_research, ollama
from ....task_worker import PermanentTaskError, RetryableTaskError, TaskContext
from ....modules.research import task_contracts

RESEARCH_TASK_TYPE = "research.answer"

validate_payload = task_contracts.validate_payload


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
                chat_history.append_assistant_message(
                    conversation_id,
                    reply,
                    task_id=context.task_id,
                    task_context=context,
                    expected_task_type=RESEARCH_TASK_TYPE,
                    expected_payload=task_payload,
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
