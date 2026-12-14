"""Standalone loopback FastAPI application for Storage backups."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI

from ..infrastructure.backup import BackupRestoreError, backup_databases, restore_databases
from .routes import create_storage_router
from .security import require_loopback_client

_DATABASE_PATH_ENV = {
    "settings": "STORAGE_SETTINGS_DB_PATH",
    "learning": "STORAGE_LEARNING_DB_PATH",
    "cloud_resources": "STORAGE_CLOUD_RESOURCES_DB_PATH",
    "task_runtime": "STORAGE_TASK_RUNTIME_DB_PATH",
}


def _configured_database_paths() -> dict[str, Path]:
    paths: dict[str, Path] = {}
    for role, env_name in _DATABASE_PATH_ENV.items():
        raw = os.getenv(env_name, "").strip()
        if not raw:
            raise BackupRestoreError(f"{env_name} is required for a complete Storage backup.")
        path = Path(raw).expanduser().resolve()
        if not path.is_file():
            raise BackupRestoreError(f"Configured {role} database is unavailable.")
        paths[role] = path
    if len(set(paths.values())) != len(paths):
        raise BackupRestoreError("Storage database paths must refer to four distinct files.")
    return paths


def _backup_configured_databases(destination: Path) -> dict[str, Any]:
    paths = _configured_database_paths()
    return backup_databases(
        paths["settings"],
        paths["learning"],
        destination,
        cloud_resources_path=paths["cloud_resources"],
        task_runtime_path=paths["task_runtime"],
    )


def create_app() -> FastAPI:
    """Create the standalone API using only Storage-owned adapters and env configuration."""
    app = FastAPI(title="Portable Storage", version="1")
    app.include_router(create_storage_router(
        backup_root=lambda: os.getenv(
            "STORAGE_BACKUP_ROOT",
            str(Path.home() / ".storage-module" / "backups"),
        ),
        backup_configured_databases=_backup_configured_databases,
        restore_databases=restore_databases,
        backup_restore_error=BackupRestoreError,
        require_client=require_loopback_client,
    ))

    @app.get("/healthz")
    def health() -> dict[str, object]:
        return {"module": "storage", "status": "ok", "contract_version": 1}

    return app


def main() -> None:
    """Run the backup API on loopback only."""
    import uvicorn

    try:
        port = int(os.getenv("STORAGE_API_PORT", "8013"))
    except ValueError as exc:
        raise SystemExit("STORAGE_API_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("STORAGE_API_PORT must be between 1 and 65535.")
    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=port,
        log_level=os.getenv("STORAGE_API_LOG_LEVEL", "info"),
    )
