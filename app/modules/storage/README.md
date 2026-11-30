# Storage primitives

Standalone, standard-library-only SQLite schema migration primitives. This package does not open or select an application database; callers supply an existing `sqlite3.Connection`.

## Install

Copy this directory into another project and run `python -m pip install .` from this directory. Import from `schema_migrations`.

## Capabilities

- Transactional, versioned migrations with checksums.
- Fail-closed handling of existing untracked schemas.
- Explicit legacy baseline adoption only after an exact reviewed schema fingerprint.
- No dependency on the host application or another internal module.

## Tests

Run `python -m pytest tests`.

## Scope

This is the first independently extracted Storage component only. Database connection policy, application schemas, backup/restore, health checks, routes and persistence repositories remain in the host until their ownership and dependency graphs are migrated.


## Private database foundation

This module owns its SQLite database path through `STORAGE_DB_PATH` (default: `~/.storage-module/storage.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
