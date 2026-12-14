# Storage module

> **Release status:** `standalone = false`. The module owns its migration engine and verified backup/restore implementation, but its API factory still accepts injected filesystem, database, and authentication ports. Replace runtime object injection with module-owned adapters and verify the standalone server before acceptance.

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

Portable SQLite migration, backup/restore, and scheduling primitives. The package can be installed and used without importing the Host application or another application module.

## Package layout

- `api/`: optional HTTP route factory; all application services are injected.
- `application/`: backup scheduling service.
- `infrastructure/`: SQLite migration lifecycle, verified backup and restore engine, and the module-owned database adapter.
- `tests/`: tests owned exclusively by this module.

The old root import paths (`storage.database`, `storage.backup`, `storage.backup_scheduler`, and `storage.schema_migrations`) remain compatibility aliases. Implementations live in their responsibility-specific packages.

## Install

Run `python -m pip install .` from this directory. Import the portable migration API from `storage`.

## Database ownership

The module owns its SQLite catalog database through `STORAGE_DB_PATH` (default: `~/.storage-module/storage.sqlite3`). It never selects or opens another module's application database. Backup/restore operations receive the target database paths explicitly from the embedding application and do not share database connections or schemas with other modules.

## Optional HTTP API

Install `python -m pip install '.[server]'` and run `portable-storage` to start the module-owned loopback API. Configure `STORAGE_BACKUP_ROOT`, `STORAGE_SETTINGS_DB_PATH`, `STORAGE_LEARNING_DB_PATH`, `STORAGE_CLOUD_RESOURCES_DB_PATH`, and `STORAGE_TASK_RUNTIME_DB_PATH`; the standalone app constructs all filesystem, database, restore, and authentication adapters inside this module. The lower-level `create_storage_router` remains available for embedding.

## Migration safety

- Transactional, versioned migrations with checksums.
- Fail-closed handling of existing untracked tables, indexes, views, and triggers.
- Exact live-schema comparison against the registered migration contract, plus SQLite integrity and foreign-key validation.
- Explicit legacy baseline adoption only after an exact reviewed schema fingerprint.
- Atomic, hash-verified SQLite snapshots and staged restores.
- Existing destinations are never overwritten.
