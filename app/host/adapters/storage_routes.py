"""Host composition adapter for the portable Storage backup API."""
from ... import db, db_backup
from ...task_routes import require_loopback_client
from ...modules.storage.api.routes import (
    BackupPruneRequest,
    BackupRequest,
    RestoreStagingPruneRequest,
    create_storage_router,
)


router = create_storage_router(
    backup_root=lambda: db.defaults.database_backup_dir,
    backup_configured_databases=lambda destination: db_backup.backup_configured_databases(destination),
    restore_databases=lambda source, destination: db_backup.restore_databases(source, destination),
    backup_restore_error=db_backup.BackupRestoreError,
    require_client=require_loopback_client,
)

__all__ = [
    "BackupRequest",
    "BackupPruneRequest",
    "RestoreStagingPruneRequest",
    "router",
]
