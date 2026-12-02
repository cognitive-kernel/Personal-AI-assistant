"""Host composition adapter for the portable Storage backup scheduler."""
from __future__ import annotations

from pathlib import Path

from ...config import defaults
from ...db_backup import backup_configured_databases
from ...modules.storage import backup_scheduler as _scheduler


class BackupScheduler(_scheduler.BackupScheduler):
    """Compatibility constructor that injects the Host backup operation."""

    def __init__(self, interval_hours: int, backup_root: str | Path) -> None:
        # Resolve the operation at execution time so Host overrides and tests can inject it.
        super().__init__(
            interval_hours,
            backup_root,
            lambda destination: backup_configured_databases(destination),
        )


def start_backup_scheduler(interval_hours: int | None = None) -> bool:
    interval = (
        defaults.database_backup_interval_hours
        if interval_hours is None
        else interval_hours
    )
    if interval == 0:
        return False
    return _scheduler.start_backup_scheduler(
        interval,
        defaults.database_backup_dir,
        backup_configured_databases,
    )


def stop_backup_scheduler(timeout: float = 5.0) -> bool:
    return _scheduler.stop_backup_scheduler(timeout=timeout)


__all__ = ["BackupScheduler", "start_backup_scheduler", "stop_backup_scheduler"]
