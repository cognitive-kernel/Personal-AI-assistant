"""Learning module HTTP API package.

The Host composition hook below binds optional Host-owned capabilities while
keeping Learning's database and application services inside the module.
"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any


def configure_host_ports(
    *,
    get_settings,
    web_sources: Any,
    usage_metrics: Any,
    ollama: Any,
    task_runtime: Any | None = None,
) -> None:
    """Bind Host capabilities to Learning's candidate lifecycle via a public API."""
    if not callable(get_settings):
        raise TypeError("get_settings must be callable.")
    from ..application import (
        candidate_lifecycle,
        curriculum_tasks as curriculum_task_service,
        learning_service,
    )
    from ..infrastructure.database import ensure_initialized, learning_connection

    learning_service.configure_runtime(
        settings_provider=get_settings,
        web_sources_provider=web_sources,
        ollama_provider=ollama,
        task_runtime=task_runtime,
    )
    curriculum_task_service.web_sources = web_sources
    curriculum_task_service.ollama = ollama
    curriculum_task_service.get_settings = get_settings

    candidate_lifecycle.configure_ports(
        db=SimpleNamespace(
            get_settings=get_settings,
            init_databases=ensure_initialized,
            learning_connection=learning_connection,
        ),
        web_sources=web_sources,
        usage_metrics=usage_metrics,
        ollama=ollama,
    )


def handle_task_cancelled(
    task: dict[str, Any],
    *,
    task_runtime: Any | None = None,
) -> Any | None:
    """Synchronize a cancelled Host Task Runtime record with Learning's domain job."""
    from ..application.task_lifecycle import LEARNING_TASK_TYPE

    if not isinstance(task, dict) or task.get("task_type") != LEARNING_TASK_TYPE:
        return None
    payload = task.get("payload")
    job_id = payload.get("job_id") if isinstance(payload, dict) else None
    if isinstance(job_id, bool) or not isinstance(job_id, int) or job_id < 1:
        return None
    if task_runtime is None:
        from ..application import learning_service

        return learning_service.cancel_job(job_id)

    from ..application import task_lifecycle
    from ..infrastructure.database import learning_connection

    return task_lifecycle.cancel_learning_job(
        job_id,
        task_runtime=task_runtime,
        learning_connection=learning_connection,
    )


def get_module_settings() -> dict[str, Any]:
    """Return Learning's module-owned default settings without Host composition."""
    from ..infrastructure.settings import get_settings

    return get_settings()


def get_storage_contract() -> dict[str, Any]:
    """Return read-only path and migration metadata for Host backup/health services."""
    from ..infrastructure.database import database_path
    from ..infrastructure.migrations import LEARNING_MIGRATIONS

    return {
        "database_path": str(database_path()),
        "migration_table": "module_schema_migrations",
        "migrations": LEARNING_MIGRATIONS,
    }


def get_assessment_attempt(job_id: int, attempt_id: int) -> dict[str, Any] | None:
    """Load one saved assessment through Learning's public data contract."""
    for value in (job_id, attempt_id):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("job_id and attempt_id must be positive integers.")
    from ..infrastructure.database import learning_connection

    with learning_connection() as connection:
        row = connection.execute(
            """SELECT j.status, j.assessment_json, a.answers_json, a.score,
                      a.correct_count, a.question_count
               FROM learning_jobs AS j
               JOIN assessment_attempts AS a ON a.job_id=j.id
               WHERE j.id=? AND a.id=?""",
            (job_id, attempt_id),
        ).fetchone()
    return dict(row) if row is not None else None


def configure_assessment_review(*, settings_provider, ollama_provider):
    """Compose the optional semantic reviewer without exposing its storage implementation."""
    if not callable(settings_provider):
        raise TypeError("settings_provider must be callable.")
    from ..application import assessment_review

    assessment_review.configure_runtime(
        settings_provider=settings_provider,
        ollama_provider=ollama_provider,
        assessment_attempt_provider=get_assessment_attempt,
    )
    return assessment_review


__all__ = [
    "configure_host_ports",
    "handle_task_cancelled",
    "get_module_settings",
    "get_storage_contract",
    "get_assessment_attempt",
    "configure_assessment_review",
]
