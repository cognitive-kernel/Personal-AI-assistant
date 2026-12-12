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
) -> None:
    """Bind Host capabilities to Learning's candidate lifecycle via a public API."""
    if not callable(get_settings):
        raise TypeError("get_settings must be callable.")
    from ..application import candidate_lifecycle, curriculum_tasks as curriculum_task_service
    from ..infrastructure.database import ensure_initialized, learning_connection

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


def get_storage_contract() -> dict[str, Any]:
    """Return read-only path and migration metadata for Host backup/health services."""
    from ..infrastructure.database import database_path
    from ..infrastructure.migrations import LEARNING_MIGRATIONS

    return {
        "database_path": str(database_path()),
        "migration_table": "module_schema_migrations",
        "migrations": LEARNING_MIGRATIONS,
    }


__all__ = ["configure_host_ports", "get_storage_contract"]
