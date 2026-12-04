"""Host adapter configuring Learning storage and task-dispatch ports for source sync."""
from types import SimpleNamespace

from app import db
from app.host.adapters.learning.learning_tasks import enqueue_learning_task
from app.host.adapters.learning.prerequisites import blocked_prerequisites
from app.modules.learning.application.ports import configure_port

configure_port("db", db)
configure_port("task_dispatch", SimpleNamespace(enqueue_learning_task=enqueue_learning_task))
configure_port("learning_prerequisites", SimpleNamespace(blocked_prerequisites=blocked_prerequisites))

from app.modules.learning.application.source_sync import (
    MAX_SNAPSHOT_CHARS,
    MAX_SOURCES_PER_CHECK,
    capture_source_snapshot,
    check_sources,
    queue_lesson_regeneration,
    record_review_decision,
    web_sources,
)

__all__ = [
    "MAX_SNAPSHOT_CHARS", "MAX_SOURCES_PER_CHECK", "capture_source_snapshot",
    "check_sources", "queue_lesson_regeneration", "record_review_decision", "web_sources",
]
