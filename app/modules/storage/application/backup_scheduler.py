"""Portable opt-in periodic backup scheduler.

The embedding application supplies the backup operation and destination. This
module never imports Host configuration or another package.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("storage_module.backup_scheduler")
BackupOperation = Callable[[Path], dict[str, Any]]
_REQUIRED_DATABASE_ROLES = frozenset(
    {"settings", "learning", "cloud_resources", "task_runtime"}
)


def validate_backup_manifest(manifest: dict[str, Any]) -> None:
    """Reject incomplete or malformed snapshots before reporting success."""
    if not isinstance(manifest, dict):
        raise RuntimeError("Scheduled backup returned an invalid manifest.")
    if manifest.get("format_version") != 3:
        raise RuntimeError("Scheduled backup must use manifest format v3.")
    databases = manifest.get("databases")
    if not isinstance(databases, dict) or set(databases) != _REQUIRED_DATABASE_ROLES:
        raise RuntimeError("Scheduled backup did not include all configured stores.")
    if any(not isinstance(metadata, dict) for metadata in databases.values()):
        raise RuntimeError("Scheduled backup returned invalid database metadata.")


class BackupScheduler:
    def __init__(
        self,
        interval_hours: int,
        backup_root: str | Path,
        backup_databases: BackupOperation,
    ) -> None:
        if (
            isinstance(interval_hours, bool)
            or not isinstance(interval_hours, int)
            or not 1 <= interval_hours <= 168
        ):
            raise ValueError("Backup interval must be between 1 and 168 hours.")
        if not callable(backup_databases):
            raise ValueError("A backup operation must be injected.")
        self._interval_seconds = interval_hours * 3600
        self._backup_root = Path(backup_root).expanduser().resolve()
        self._backup_databases = backup_databases
        self._stop_event = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="database-backup-scheduler",
            daemon=True,
        )

    @property
    def is_alive(self) -> bool:
        return self._thread.is_alive()

    def start(self) -> None:
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> bool:
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join(timeout=max(0.0, timeout))
        return not self._thread.is_alive()

    def _run(self) -> None:
        while not self._stop_event.wait(self._interval_seconds):
            backup_id = datetime.now(timezone.utc).strftime("snapshot-%Y%m%dT%H%M%S%fZ")
            destination = self._backup_root / backup_id
            try:
                manifest = self._backup_databases(destination)
                validate_backup_manifest(manifest)
                logger.info("Scheduled database backup completed: %s", backup_id)
            except Exception:
                logger.exception("Scheduled database backup failed.")


_scheduler: BackupScheduler | None = None
_scheduler_lock = threading.Lock()


def start_backup_scheduler(
    interval_hours: int,
    backup_root: str | Path,
    backup_databases: BackupOperation,
) -> bool:
    """Start only when an explicit positive interval is configured."""
    global _scheduler
    if interval_hours == 0:
        return False
    candidate = BackupScheduler(interval_hours, backup_root, backup_databases)
    with _scheduler_lock:
        if _scheduler is not None and _scheduler.is_alive:
            return False
        _scheduler = candidate
        _scheduler.start()
    logger.info("Periodic database backups enabled with interval=%s hours.", interval_hours)
    return True


def stop_backup_scheduler(timeout: float = 5.0) -> bool:
    global _scheduler
    with _scheduler_lock:
        current = _scheduler
    if current is None:
        return True
    stopped = current.stop(timeout=timeout)
    with _scheduler_lock:
        if stopped and _scheduler is current:
            _scheduler = None
    if not stopped:
        logger.warning("Database backup scheduler did not stop before the shutdown deadline.")
    return stopped
