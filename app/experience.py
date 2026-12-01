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
    mutation_guard = getattr(task_context, "mutation_guard", None)
    if not callable(mutation_guard):
        raise ValueError("TaskContext must expose the Task Runtime mutation_guard protocol.")
    with mutation_guard(
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
    ) as assert_current:
        if not callable(assert_current):
            raise TypeError("Task Runtime mutation_guard must yield an ownership assertion.")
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


_implementation.configure_runtime(
    ollama_provider=_host_ollama,
    settings_provider=_host_db.get_settings,
    task_guard_factory=_task_mutation_guard,
    retained_knowledge_provider=_load_retained_knowledge,
)

sys.modules[__name__] = _implementation
