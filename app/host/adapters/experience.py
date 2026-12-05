"""Host composition adapter for the portable Experience service."""
import sys
import os
from contextlib import contextmanager
from typing import Any

from app import db as _host_db
from app.config import defaults
from app import ollama as _host_ollama
from app.modules.experience import service as _implementation
from app.modules.experience.infrastructure.learning_client import get_retained_knowledge_item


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


os.environ.setdefault(
    "EXPERIENCE_LEARNING_API_BASE_URL", f"http://127.0.0.1:{defaults.port}"
)
os.environ.setdefault(
    "EXPERIENCE_API_BASE_URL", f"http://127.0.0.1:{defaults.port}"
)

_implementation.configure_runtime(
    ollama_provider=_host_ollama,
    settings_provider=_host_db.get_settings,
    task_guard_factory=_task_mutation_guard,
    retained_knowledge_provider=get_retained_knowledge_item,
)

# Preserve the legacy app.experience import while keeping composition outside the package.
sys.modules["app.experience"] = _implementation
sys.modules[__name__] = _implementation
