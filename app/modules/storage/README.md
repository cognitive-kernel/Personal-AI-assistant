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
