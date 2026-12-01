"""Host adapter for Experience task fencing, LLM, and retained-knowledge ports."""
import sys
from contextlib import contextmanager
from typing import Any

from app import db as _host_db
from app import ollama as _host_ollama
from app.modules.experience import service as _implementation


@contextmanager
def _task_mutation_guard(
    task_context: Any,
    *,
    expected_task_type: str,
    expected_payload: dict[str, Any],
):
    if task_context is None:
        raise ValueError("A TaskContext is required for fenced Experience mutations.")
    if not isinstance(expected_task_type, str) or not expected_task_type.strip():
        raise ValueError("expected_task_type must be non-empty.")
    if not isinstance(expected_payload, dict) or not expected_payload:
        raise ValueError("expected_payload must be a non-empty mapping.")

    with _implementation.learning_connection() as task_connection:
        task_connection.execute("BEGIN IMMEDIATE")

        def assert_current() -> None:
            task_context.assert_current(
                task_connection,
                expected_task_type=expected_task_type,
                expected_payload=expected_payload,
            )

        assert_current()
        yield assert_current
        assert_current()


def _load_retained_knowledge(knowledge_id: int):
    with _implementation.learning_connection() as connection:
        row = connection.execute(
            "SELECT id, topic, content, version, status FROM knowledge_items WHERE id=?",
            (knowledge_id,),
        ).fetchone()
    return dict(row) if row is not None else None


_implementation.learning_connection = _host_db.learning_connection
_implementation.configure_runtime(
    ollama_provider=_host_ollama,
    settings_provider=_host_db.get_settings,
    task_guard_factory=_task_mutation_guard,
    retained_knowledge_provider=_load_retained_knowledge,
)

sys.modules[__name__] = _implementation
