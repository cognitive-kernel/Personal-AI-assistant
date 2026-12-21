# Storage module

> **Release status:** `standalone = true`. Linux/Windows clean-copy install and core smoke, module-owned migration/backup/restore, Host backup/restore routes, all-module database snapshots, retention/staging cleanup, and scheduler lifecycle/failure recovery have passed. Full-project acceptance remains deferred until all 17 modules are independent.

Portable SQLite migration, verified backup/restore, and scheduling primitives. The core package uses only the Python standard library. The optional HTTP server is provided by the `server` extra.

## Package layout

- `api/`: optional HTTP route factory and standalone application.
- `application/`: backup scheduling service.
- `infrastructure/`: SQLite migration lifecycle, verified backup/restore engine, and module-owned catalog database adapter.
- `tests/`: tests owned exclusively by this module.

The old root import paths (`storage.database`, `storage.backup`, `storage.backup_scheduler`, and `storage.schema_migrations`) remain compatibility aliases. Implementations live in their responsibility-specific packages.

## Install

Core primitives:

```powershell
python -m pip install .
```

Optional loopback HTTP API:

```powershell
python -m pip install ".[server]"
portable-storage
```

Import the migration API from `storage`. The distribution name is `portable-storage-primitives`; the Python import package is `storage`.

## Database ownership

The module owns its SQLite catalog database through `STORAGE_DB_PATH` (default: `~/.storage-module/storage.sqlite3`). It never selects or opens another module's application database. Backup/restore operations receive the target database paths explicitly through the module's configuration boundary and do not share database connections or schemas with other modules.

## Standalone API

The standalone app constructs its own filesystem, database-path, restore, and loopback-authentication adapters. Configure:

- `STORAGE_BACKUP_ROOT`
- `STORAGE_SETTINGS_DB_PATH`
- `STORAGE_LEARNING_DB_PATH`
- `STORAGE_CLOUD_RESOURCES_DB_PATH`
- `STORAGE_TASK_RUNTIME_DB_PATH`

The API binds only to `127.0.0.1`. The lower-level `create_storage_router` remains available for embedding and accepts explicit ports; it does not import Host configuration or database implementations.

## Backup contract

- Format v3 includes settings, learning, cloud-resources, and Task Runtime databases.
- Legacy v1 and v2 bundles remain readable for restore compatibility.
- Scheduled backups require the complete four-store v3 role set.
- Restore validates the manifest, hashes, SQLite integrity, and schema metadata before publishing into a new staging directory.
- Existing destinations are never overwritten; live database paths are never modified by staging restore.

## Migration safety

- Transactional, versioned migrations with checksums.
- Fail-closed handling of existing untracked tables, indexes, views, and triggers.
- Exact live-schema comparison against the registered migration contract, plus SQLite integrity and foreign-key validation.
- Explicit legacy baseline adoption only after an exact reviewed schema fingerprint.
- Verified pre-migration backup before applying pending migrations.
