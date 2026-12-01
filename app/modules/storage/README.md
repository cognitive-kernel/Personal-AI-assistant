# Storage primitives

Standalone, standard-library-only SQLite schema migration primitives. This package does not open or select an application database; callers supply an existing `sqlite3.Connection`.

## Install

Copy this directory into another project and run `python -m pip install .` from this directory. Import from `schema_migrations`.

## Optional HTTP API

Install with `python -m pip install '.[http]'` to use `schema_migrations.api.create_storage_router`. The route factory requires explicit filesystem, database backup/restore and authentication ports.

## Capabilities

- Transactional, versioned migrations with checksums.
- Fail-closed handling of existing untracked tables, indexes, views and triggers.
- Exact live-schema comparison against the registered migration contract, plus SQLite integrity and foreign-key validation.
- Explicit legacy baseline adoption only after an exact reviewed schema fingerprint.
- `backup.py` creates atomic, hash-verified SQLite snapshots and stages restores only after checksum, integrity, foreign-key and manifest validation. Database paths are supplied through an explicit provider; no Host configuration is imported.
- The optional API route factory receives backup/restore and authentication ports.
- No dependency on the host application or another internal module.

## Tests

Run `python -m pytest tests`.

## Scope

This package includes the portable local backup/restore HTTP route factory. It receives backup-root, database backup/restore and authentication ports from the Host; it does not import Host configuration or database modules. Database connection policy, application schemas, health checks and persistence repositories remain Host-owned; Host only injects the configured database paths into the portable backup engine.


## Private database foundation

This module owns its SQLite database path through `STORAGE_DB_PATH` (default: `~/.storage-module/storage.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete. Existing migration checksums remain stable; schema drift and unknown future migration history fail closed.
